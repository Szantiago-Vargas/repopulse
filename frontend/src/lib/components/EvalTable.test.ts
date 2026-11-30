import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import EvalTable from './EvalTable.svelte';
import type { EvalRun } from '#lib/types';

const run: EvalRun = {
	id: '1',
	name: 'phase5',
	model: 'fake',
	total: 3,
	passed: 2,
	failed: 1,
	pass_rate: 2 / 3,
	created_at: '2026-11-30T00:00:00Z',
	results: [{ case_id: 'c1', passed: true, target_file_identified: true, root_cause_identified: true }]
};

describe('EvalTable', () => {
	it('shows empty state', () => {
		render(EvalTable, { runs: [] });
		expect(screen.getByTestId('empty')).toBeInTheDocument();
	});

	it('renders pass/fail metrics', () => {
		render(EvalTable, { runs: [run] });
		expect(screen.getByText('phase5')).toBeInTheDocument();
		expect(screen.getByTestId('pass-rate').textContent).toBe('67%');
		expect(screen.getByTestId('case-result').textContent).toContain('c1');
	});
});
