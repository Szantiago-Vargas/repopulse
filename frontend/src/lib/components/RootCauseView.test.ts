import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import RootCauseView from './RootCauseView.svelte';
import type { FinalAnswer } from '#lib/types';

describe('RootCauseView', () => {
	it('shows empty state', () => {
		render(RootCauseView, { answer: null });
		expect(screen.getByTestId('empty')).toBeInTheDocument();
	});

	it('renders root cause, evidence, and suggested diff', () => {
		const answer: FinalAnswer = {
			root_cause: 'off-by-one in range',
			summary: 'loop excludes last element',
			suggested_patch: '-for i in range(1, n):\n+for i in range(1, n + 1):',
			evidence: [{ file: 'range_total.py', start_line: 4, end_line: 4, note: 'loop bound' }]
		};
		render(RootCauseView, { answer });
		expect(screen.getByTestId('root-cause').textContent).toContain('off-by-one');
		expect(screen.getByTestId('summary').textContent).toContain('loop excludes');
		expect(screen.getByTestId('suggested-patch').textContent).toContain('n + 1');
		expect(screen.getByTestId('evidence').textContent).toContain('range_total.py');
	});
});
