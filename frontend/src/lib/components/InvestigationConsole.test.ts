import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import InvestigationConsole from './InvestigationConsole.svelte';
import type { AgentEvent } from '#lib/types';

describe('InvestigationConsole', () => {
	it('shows empty state and idle', () => {
		render(InvestigationConsole, { props: { events: [], streaming: false } });
		expect(screen.getByTestId('empty')).toBeInTheDocument();
		expect(screen.getByTestId('status').textContent).toContain('idle');
	});

	it('renders live tool calls and streaming state', () => {
		const events: AgentEvent[] = [
			{ kind: 'start', data: {} },
			{ kind: 'tool_call', data: { name: 'read_file', arguments: { file_path: 'a.rs' } } },
			{ kind: 'tool_result', data: { name: 'read_file', result: { content: 'x' } } },
			{ kind: 'final', data: { root_cause: 'bug' } }
		];
		render(InvestigationConsole, { props: { events, streaming: true } });
		expect(screen.getByTestId('status').textContent).toContain('streaming');
		const kinds = screen.getAllByTestId('event').map((e) => e.getAttribute('data-kind'));
		expect(kinds).toEqual(['start', 'tool_call', 'tool_result', 'final']);
		expect(screen.getAllByText('read_file').length).toBeGreaterThan(0);
	});
});
