import { render, screen } from '@testing-library/svelte';
import { fireEvent } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import RepoForm from './RepoForm.svelte';

describe('RepoForm', () => {
	it('renders fields and submits a repository', async () => {
		const onregister = vi.fn();
		render(RepoForm, { onregister });

		await fireEvent.input(screen.getByTestId('name'), { target: { value: 'my-repo' } });
		await fireEvent.input(screen.getByTestId('source'), { target: { value: 'https://github.com/a/b.git' } });
		await fireEvent.change(screen.getByTestId('source_type'), { target: { value: 'git_url' } });
		await fireEvent.click(screen.getByTestId('submit'));

		expect(onregister).toHaveBeenCalledTimes(1);
		const payload = onregister.mock.calls[0][0];
		expect(payload.name).toBe('my-repo');
		expect(payload.source).toBe('https://github.com/a/b.git');
		expect(payload.source_type).toBe('git_url');
	});

	it('supports local_path source type', async () => {
		const onregister = vi.fn();
		render(RepoForm, { onregister });
		await fireEvent.input(screen.getByTestId('name'), { target: { value: 'local' } });
		await fireEvent.input(screen.getByTestId('source'), { target: { value: '/srv/code' } });
		await fireEvent.change(screen.getByTestId('source_type'), { target: { value: 'local_path' } });
		await fireEvent.click(screen.getByTestId('submit'));
		expect(onregister.mock.calls[0][0].source_type).toBe('local_path');
	});
});
