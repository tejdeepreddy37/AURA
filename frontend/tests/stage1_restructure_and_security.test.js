import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const frontendDir = path.resolve(import.meta.dirname, '..');
const readFrontend = (relPath) => fs.readFileSync(path.join(frontendDir, relPath), 'utf8');

test('Sidebar exposes the 5 restructured destinations with soft-violet design tokens', () => {
  const sidebar = readFrontend('src/components/Sidebar.tsx');
  for (const label of ['Overview', 'Data', 'Investigations', 'Reports & Insights', 'Governance']) {
    assert.ok(sidebar.includes(label), `Missing nav item: ${label}`);
  }
  assert.ok(!sidebar.includes('Analytics & Modelling'), 'Analytics & Modelling should be consolidated');
  assert.match(sidebar, /bg-white\/95|bg-\[#EDE5FF\]/);
  assert.match(sidebar, /#7650D8/);
  assert.match(sidebar, /#E6DFF5/);
});

test('Header removes fake search/bell clutter and displays workspace context', () => {
  const header = readFrontend('src/components/Header.tsx');
  assert.ok(!header.includes('⌘ K'), 'Fake search shortcut should be removed');
  assert.ok(!header.includes('Search investigations, tasks...'), 'Fake search input should be removed');
  assert.match(header, /VIEW_TITLES/);
  assert.match(header, /Reports & Insights/);
  assert.ok(!header.includes('Tejdeep'), 'Header must never hardcode individual identity');
});

test('Active frontend views contain zero misleading Power BI claims', () => {
  for (const rel of [
    'src/views/OverviewLandingView.tsx',
    'src/views/InvestigationStudioView.tsx',
    'src/views/DashboardView.tsx',
    'src/components/Sidebar.tsx',
    'src/components/Header.tsx',
  ]) {
    const content = readFrontend(rel);
    assert.ok(!/Power BI/i.test(content), `Found misleading Power BI text in ${rel}`);
  }
});

test('App.tsx gates session query on validated user and navigates to /overview or intended route post-login', () => {
  const app = readFrontend('src/App.tsx');
  assert.match(app, /enabled:\s*!!token\s*&&\s*!!currentUser/);
  assert.match(app, /PROTECTED_ROUTE_TO_VIEW/);
  assert.match(app, /aura_intended_route/);
  assert.match(app, /window\.history\.pushState\(null, '', '\/overview'\)/);
  assert.match(app, /if \(!token \|\| \(!isUserLoading && !currentUser\)\)/);
  assert.match(app, /if \(isSessionLoading \|\| !currentUser\)/);
});
