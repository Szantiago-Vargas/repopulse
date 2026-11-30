import { render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import RepoList from './RepoList.svelte';
import type { Repository } from '#lib/types';

const repo: Repository = {
	id: '1',
	name: 'demo',
	source: 'https://github.com/a/b.git',
	source_type: 'git_url',
	status: 'indexed',
	created_at: '2026-11-30T00:00:00Z',
	updated_at: '2026-11-30T00:00:00Z'
};

describe('RepoList', () => {
	it('shows empty state', () => {
		render(RepoList, { repositories: [] });
		expect(screen.getByTestId('empty')).toBeInTheDocument();
	});

	it('renders repositories with status', () => {
		render(RepoList, { repositories: [repo] });
		expect(screen.getByText('demo')).toBeInTheDocument();
		expect(screen.getByTestId('status').textContent).toBe('indexed');
	});

	it('emits onindex and oninvestigate', async () => {
		const onindex = vi.fn();
		const oninvestigate = vi.fn();
		const { getByTestId } = render(RepoList, { repositories: [repo], onindex, oninvestigate });
		await getByTestId('index').click();
		await getByTestId('investigate').click();
		expect(onindex).toHaveBeenCalledWith(repo);
		expect(oninvestigate).toHaveBeenCalledWith(repo);
	});
});
