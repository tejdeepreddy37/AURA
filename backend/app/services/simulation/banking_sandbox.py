"""
AURA Banking Simulation — Deterministic Pure Causal Math Engine
Independent of FastAPI, SQLAlchemy, databases, agents, and external state.
"""
from dataclasses import dataclass
from enum import Enum
import math
from typing import Dict, Mapping, List, Optional, Any
from datetime import datetime, timezone


class GatewayStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"


class ConsequenceOutcome(str, Enum):
    RECOVERED = "RECOVERED"
    PARTIAL_IMPROVEMENT = "PARTIAL_IMPROVEMENT"
    NO_EFFECT = "NO_EFFECT"
    DEGRADED = "DEGRADED"


def _validate_finite(value: float, name: str) -> None:
    """Validate that a float value is finite (not NaN or infinite)."""
    if not isinstance(value, (int, float)) or math.isnan(value) or math.isinf(value):
        raise ValueError(f"{name} must be a finite real number, got {value}")


@dataclass(frozen=True)
class GatewayProfile:
    gateway_id: str
    status: GatewayStatus
    success_rate: float
    latency_ms: float

    def __post_init__(self):
        if not isinstance(self.gateway_id, str) or not self.gateway_id.strip():
            raise ValueError(f"gateway_id must be a non-empty string, got {self.gateway_id!r}")
        if not isinstance(self.status, GatewayStatus):
            raise ValueError(f"status must be an instance of GatewayStatus, got {self.status!r}")
        
        _validate_finite(self.success_rate, "success_rate")
        if not (0.0 <= self.success_rate <= 1.0):
            raise ValueError(f"success_rate must be in [0.0, 1.0], got {self.success_rate}")
        
        _validate_finite(self.latency_ms, "latency_ms")
        if self.latency_ms < 0.0:
            raise ValueError(f"latency_ms must be >= 0.0, got {self.latency_ms}")


@dataclass(frozen=True)
class TwoGatewayRoutingState:
    stale_gateway_id: str
    healthy_gateway_id: str
    stale_fraction: float

    def __post_init__(self):
        if not isinstance(self.stale_gateway_id, str) or not self.stale_gateway_id.strip():
            raise ValueError(f"stale_gateway_id must be a non-empty string, got {self.stale_gateway_id!r}")
        if not isinstance(self.healthy_gateway_id, str) or not self.healthy_gateway_id.strip():
            raise ValueError(f"healthy_gateway_id must be a non-empty string, got {self.healthy_gateway_id!r}")
        if self.stale_gateway_id == self.healthy_gateway_id:
            raise ValueError(
                f"stale_gateway_id and healthy_gateway_id cannot be identical: '{self.stale_gateway_id}'"
            )

        _validate_finite(self.stale_fraction, "stale_fraction")
        if not (0.0 <= self.stale_fraction <= 1.0):
            raise ValueError(f"stale_fraction must be in [0.0, 1.0], got {self.stale_fraction}")


@dataclass(frozen=True)
class BankingTelemetry:
    success_rate: float
    error_rate: float
    latency_ms: float
    stale_fraction: float
    healthy_fraction: float

    def __post_init__(self):
        _validate_finite(self.success_rate, "success_rate")
        if not (0.0 <= self.success_rate <= 1.0):
            raise ValueError(f"success_rate must be in [0.0, 1.0], got {self.success_rate}")

        _validate_finite(self.error_rate, "error_rate")
        if not (0.0 <= self.error_rate <= 1.0):
            raise ValueError(f"error_rate must be in [0.0, 1.0], got {self.error_rate}")

        _validate_finite(self.latency_ms, "latency_ms")
        if self.latency_ms < 0.0:
            raise ValueError(f"latency_ms must be >= 0.0, got {self.latency_ms}")

        _validate_finite(self.stale_fraction, "stale_fraction")
        if not (0.0 <= self.stale_fraction <= 1.0):
            raise ValueError(f"stale_fraction must be in [0.0, 1.0], got {self.stale_fraction}")

        _validate_finite(self.healthy_fraction, "healthy_fraction")
        if not (0.0 <= self.healthy_fraction <= 1.0):
            raise ValueError(f"healthy_fraction must be in [0.0, 1.0], got {self.healthy_fraction}")


# Source-derived canonical baseline gateway profiles
DEFAULT_GATEWAY_ALPHA = GatewayProfile(
    gateway_id="GATEWAY_ALPHA",
    status=GatewayStatus.DEGRADED,
    success_rate=0.15,
    latency_ms=680.0
)

DEFAULT_GATEWAY_BETA = GatewayProfile(
    gateway_id="GATEWAY_BETA",
    status=GatewayStatus.HEALTHY,
    success_rate=0.998,
    latency_ms=85.0
)

DEFAULT_PROCESSORS: Dict[str, GatewayProfile] = {
    DEFAULT_GATEWAY_ALPHA.gateway_id: DEFAULT_GATEWAY_ALPHA,
    DEFAULT_GATEWAY_BETA.gateway_id: DEFAULT_GATEWAY_BETA
}


class BankingSimulationEngine:
    """Pure mathematical simulation engine for two-gateway banking payment routing."""

    @staticmethod
    def calculate_telemetry(
        routing: TwoGatewayRoutingState,
        profiles: Mapping[str, GatewayProfile]
    ) -> BankingTelemetry:
        """Deterministically calculate aggregate banking metrics from routing state and gateway profiles.
        
        Preserves full double precision without internal rounding.
        """
        if routing.stale_gateway_id not in profiles:
            raise KeyError(f"Stale gateway profile '{routing.stale_gateway_id}' not found in profiles")
        if routing.healthy_gateway_id not in profiles:
            raise KeyError(f"Healthy gateway profile '{routing.healthy_gateway_id}' not found in profiles")

        p_stale = profiles[routing.stale_gateway_id]
        p_healthy = profiles[routing.healthy_gateway_id]

        w_stale = routing.stale_fraction
        w_healthy = 1.0 - w_stale

        success_rate = w_stale * p_stale.success_rate + w_healthy * p_healthy.success_rate
        latency = w_stale * p_stale.latency_ms + w_healthy * p_healthy.latency_ms
        error_rate = 1.0 - success_rate

        return BankingTelemetry(
            success_rate=success_rate,
            error_rate=error_rate,
            latency_ms=latency,
            stale_fraction=w_stale,
            healthy_fraction=w_healthy
        )

    @staticmethod
    def apply_canary_probe(
        routing: TwoGatewayRoutingState,
        probe_fraction: float
    ) -> TwoGatewayRoutingState:
        """Pure function: returns a new TwoGatewayRoutingState with traffic diverted from the stale route.
        
        Clamps new stale fraction to 0.0 minimum: max(0.0, stale_fraction - probe_fraction).
        """
        _validate_finite(probe_fraction, "probe_fraction")
        if not (0.0 <= probe_fraction <= 1.0):
            raise ValueError(f"probe_fraction must be in [0.0, 1.0], got {probe_fraction}")

        new_stale = max(0.0, routing.stale_fraction - probe_fraction)
        return TwoGatewayRoutingState(
            stale_gateway_id=routing.stale_gateway_id,
            healthy_gateway_id=routing.healthy_gateway_id,
            stale_fraction=new_stale
        )

    @staticmethod
    def apply_remediation(routing: TwoGatewayRoutingState) -> TwoGatewayRoutingState:
        """Pure function: completely cuts off stale route traffic by setting stale_fraction to 0.0."""
        return TwoGatewayRoutingState(
            stale_gateway_id=routing.stale_gateway_id,
            healthy_gateway_id=routing.healthy_gateway_id,
            stale_fraction=0.0
        )

    @staticmethod
    def classify_consequence(
        before: BankingTelemetry,
        after: BankingTelemetry,
        objective_threshold: float = 0.90,
        epsilon: float = 0.005
    ) -> ConsequenceOutcome:
        """Classify consequence outcome using legacy precedence and boundary thresholds:
        
        1. RECOVERED if after.success_rate >= objective_threshold (default 0.90)
        2. PARTIAL_IMPROVEMENT if delta > epsilon and below threshold
        3. NO_EFFECT if abs(delta) <= epsilon
        4. DEGRADED otherwise (delta < -epsilon)
        
        epsilon=0.005 is preserved as an explicitly documented initial design choice.
        """
        _validate_finite(objective_threshold, "objective_threshold")
        _validate_finite(epsilon, "epsilon")
        if not (0.0 <= objective_threshold <= 1.0):
            raise ValueError(f"objective_threshold must be in [0.0, 1.0], got {objective_threshold}")
        if epsilon < 0.0:
            raise ValueError(f"epsilon must be >= 0.0, got {epsilon}")

        delta = after.success_rate - before.success_rate

        if after.success_rate >= objective_threshold:
            return ConsequenceOutcome.RECOVERED
        if abs(delta) <= epsilon or math.isclose(abs(delta), epsilon, abs_tol=1e-9):
            return ConsequenceOutcome.NO_EFFECT
        if delta > epsilon:
            return ConsequenceOutcome.PARTIAL_IMPROVEMENT
        return ConsequenceOutcome.DEGRADED


# ---------------------------------------------------------------------------
# Controlled Financial Ledger & Reconciliation Engine
# ---------------------------------------------------------------------------
@dataclass
class BankAccount:
    account_id: str
    user_id: str
    user_name: str
    initial_balance: float
    current_balance: float
    currency: str = "INR"

@dataclass
class FinancialTransaction:
    transaction_id: str
    account_id: str
    amount: float
    beneficiary_id: str
    beneficiary_name: str
    transaction_type: str  # DEBIT, CREDIT, RECOVERY_CREDIT
    status: str            # COMPLETED, SUSPICIOUS, BLOCKED, RECOVERED
    device_id: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: Optional[str] = None

class ControlledFinancialLedger:
    """In-memory controlled financial ledger for synthetic reconciliation demonstrations."""
    
    def __init__(self):
        self._accounts: Dict[str, BankAccount] = {
            "ACC-10428": BankAccount(
                account_id="ACC-10428",
                user_id="USR-1042",
                user_name="P TejDeep Reddy",
                initial_balance=125000.0,
                current_balance=125000.0,
                currency="INR"
            )
        }
        self._transactions: Dict[str, FinancialTransaction] = {}
        self._recovery_records: Dict[str, Dict[str, Any]] = {}
        self._instance_accounts: Dict[str, Dict[str, BankAccount]] = {}
        self._instance_transactions: Dict[str, Dict[str, FinancialTransaction]] = {}
        self._instance_recovery_records: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def get_account(self, account_id: str = "ACC-10428", instance_id: Optional[str] = None) -> Optional[BankAccount]:
        if instance_id:
            if instance_id not in self._instance_accounts:
                base = self._accounts.get(account_id)
                self._instance_accounts[instance_id] = {
                    account_id: BankAccount(
                        account_id=account_id,
                        user_id=base.user_id if base else "USR-1042",
                        user_name=base.user_name if base else "P TejDeep Reddy",
                        initial_balance=base.initial_balance if base else 125000.0,
                        current_balance=base.initial_balance if base else 125000.0,
                        currency="INR"
                    )
                }
            return self._instance_accounts[instance_id].get(account_id)
        return self._accounts.get(account_id)

    def record_unauthorized_debit(
        self,
        account_id: str,
        amount: float,
        transaction_id: str = "TXN-92881",
        beneficiary_id: str = "BEN-9921",
        beneficiary_name: str = "Unknown Mule Account",
        instance_id: Optional[str] = None,
    ) -> FinancialTransaction:
        if instance_id:
            if instance_id not in self._instance_transactions:
                self._instance_transactions[instance_id] = {}
            # Idempotency check: do not double-debit on repeat requests
            if transaction_id in self._instance_transactions[instance_id]:
                return self._instance_transactions[instance_id][transaction_id]

            acc = self.get_account(account_id, instance_id=instance_id)
            if not acc:
                raise KeyError(f"Account {account_id} not found in ledger")
            acc.current_balance = max(0.0, acc.current_balance - amount)

            ts = datetime.now(timezone.utc).isoformat()
            txn = FinancialTransaction(
                transaction_id=transaction_id,
                account_id=account_id,
                amount=amount,
                beneficiary_id=beneficiary_id,
                beneficiary_name=beneficiary_name,
                transaction_type="DEBIT",
                status="SUSPICIOUS",
                timestamp=ts,
            )
            self._instance_transactions[instance_id][transaction_id] = txn
            self._transactions[transaction_id] = txn
            return txn

        # Global fallback with idempotency check
        if transaction_id in self._transactions:
            return self._transactions[transaction_id]

        acc = self._accounts.get(account_id)
        if not acc:
            raise KeyError(f"Account {account_id} not found in ledger")
        acc.current_balance = max(0.0, acc.current_balance - amount)
        ts = datetime.now(timezone.utc).isoformat()
        txn = FinancialTransaction(
            transaction_id=transaction_id,
            account_id=account_id,
            amount=amount,
            beneficiary_id=beneficiary_id,
            beneficiary_name=beneficiary_name,
            transaction_type="DEBIT",
            status="SUSPICIOUS",
            timestamp=ts,
        )
        self._transactions[transaction_id] = txn
        return txn

    def record_blocked_retry(
        self,
        account_id: str,
        amount: float,
        transaction_id: str = "TXN-92882",
        beneficiary_id: str = "BEN-9921",
        beneficiary_name: str = "Unknown Mule Account",
        instance_id: Optional[str] = None,
    ) -> FinancialTransaction:
        if instance_id:
            if instance_id not in self._instance_transactions:
                self._instance_transactions[instance_id] = {}
            if transaction_id in self._instance_transactions[instance_id]:
                return self._instance_transactions[instance_id][transaction_id]

            ts = datetime.now(timezone.utc).isoformat()
            txn = FinancialTransaction(
                transaction_id=transaction_id,
                account_id=account_id,
                amount=amount,
                beneficiary_id=beneficiary_id,
                beneficiary_name=beneficiary_name,
                transaction_type="DEBIT",
                status="BLOCKED",
                timestamp=ts,
            )
            self._instance_transactions[instance_id][transaction_id] = txn
            self._transactions[transaction_id] = txn
            return txn

        if transaction_id in self._transactions:
            return self._transactions[transaction_id]

        ts = datetime.now(timezone.utc).isoformat()
        txn = FinancialTransaction(
            transaction_id=transaction_id,
            account_id=account_id,
            amount=amount,
            beneficiary_id=beneficiary_id,
            beneficiary_name=beneficiary_name,
            transaction_type="DEBIT",
            status="BLOCKED",
            timestamp=ts,
        )
        self._transactions[transaction_id] = txn
        return txn

    def execute_controlled_recovery(
        self,
        incident_id: str,
        account_id: str,
        amount: float,
        recovery_id: str = "REC-92881",
        instance_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if instance_id:
            if instance_id not in self._instance_recovery_records:
                self._instance_recovery_records[instance_id] = {}
            if recovery_id in self._instance_recovery_records[instance_id]:
                raise ValueError(f"Duplicate recovery record {recovery_id} rejected")

            acc = self.get_account(account_id, instance_id=instance_id)
            if not acc:
                raise KeyError(f"Account {account_id} not found in ledger")

            acc.current_balance += amount
            rec = {
                "recovery_id": recovery_id,
                "incident_id": incident_id,
                "account_id": account_id,
                "amount": amount,
                "status": "RECONCILED",
                "initial_balance": acc.initial_balance,
                "reconciled_balance": acc.current_balance
            }
            self._instance_recovery_records[instance_id][recovery_id] = rec
            self._recovery_records[recovery_id] = rec
            return rec

        acc = self._accounts.get(account_id)
        if not acc:
            raise KeyError(f"Account {account_id} not found in ledger")

        if recovery_id in self._recovery_records:
            raise ValueError(f"Duplicate recovery record {recovery_id} rejected")

        acc.current_balance += amount
        rec = {
            "recovery_id": recovery_id,
            "incident_id": incident_id,
            "account_id": account_id,
            "amount": amount,
            "status": "RECONCILED",
            "initial_balance": acc.initial_balance,
            "reconciled_balance": acc.current_balance
        }
        self._recovery_records[recovery_id] = rec
        return rec

    def get_transactions(self, instance_id: Optional[str] = None) -> List[FinancialTransaction]:
        if instance_id:
            return list(self._instance_transactions.get(instance_id, {}).values())
        return list(self._transactions.values())

    def get_recovery_records(self, instance_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if instance_id:
            return list(self._instance_recovery_records.get(instance_id, {}).values())
        return list(self._recovery_records.values())


_ledger_instance: Optional[ControlledFinancialLedger] = None

def get_controlled_ledger() -> ControlledFinancialLedger:
    global _ledger_instance
    if _ledger_instance is None:
        _ledger_instance = ControlledFinancialLedger()
    return _ledger_instance


