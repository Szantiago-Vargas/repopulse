import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { API_BASE_URL, listRepositories, registerRepository, streamInvestigation } from './api';

function mockFetchOnce(body: unknown, init: { ok?: boolean; status?: number } = {}) {
	const resp = {
		ok: init.ok ?? true,
		status: init.status ?? 200,
		statusText: 'OK',
		json: async () => body,
		text: async () => JSON.stringify(body)
	};
	const fn = vi.fn().mockResolvedValue(resp);
	vi.stubGlobal('fetch', fn);
	return fn;
}

beforeEach(() => vi.restoreAllMocks());
afterEach(() => vi.unstubAllGlobals());

describe('api', () => {
	it('API_BASE_URL defaults to localhost backend', () => {
		expect(API_BASE_URL).toBe('http://localhost:8000');
	});

	it('listRepositories GETs /repositories', async () => {
		const fn = mockFetchOnce([{ id: '1', name: 'x', source: 's', source_type: 'git_url', status: 'registered', created_at: '', updated_at: '' }]);
		const repos = await listRepositories();
		expect(fn).toHaveBeenCalledWith(`${API_BASE_URL}/repositories`);
		expect(repos[0].name).toBe('x');
	});

	it('registerRepository POSTs JSON', async () => {
		const fn = mockFetchOnce({ id: '1' });
		await registerRepository({ name: 'n', source: 'src', source_type: 'git_url' });
		expect(fn).toHaveBeenCalledWith(
			`${API_BASE_URL}/repositories`,
			expect.objectContaining({ method: 'POST', body: JSON.stringify({ name: 'n', source: 'src', source_type: 'git_url' }) })
		);
	});

	it('throws on non-ok', async () => {
		mockFetchOnce('nope', { ok: false, status: 500 });
		await expect(listRepositories()).rejects.toThrow();
	});
});

describe('streamInvestigation (SSE)', () => {
	it('streams events from a readable body', async () => {
		const sseText = 'event: start\ndata: {}\n\nevent: tool_call\ndata: {"name":"read_file"}\n\nevent: final\ndata: {"root_cause":"x"}\n\n';
		const stream = new ReadableStream<Uint8Array>({
			start(controller) {
				controller.enqueue(new TextEncoder().encode(sseText));
				controller.close();
			}
		});
		const fn = vi.fn().mockResolvedValue({ ok: true, body: stream, status: 200, statusText: 'OK', text: async () => '' });
		vi.stubGlobal('fetch', fn);

		const events: { kind: string; data: Record<string, unknown> }[] = [];
		await streamInvestigation({ repository_id: 'r', bug_report: 'bug' }, (e) => events.push(e));

		expect(fn).toHaveBeenCalledWith(`${API_BASE_URL}/investigations`, expect.objectContaining({ method: 'POST' }));
		expect(events.map((e) => e.kind)).toEqual(['start', 'tool_call', 'final']);
		expect(events[1].data.name).toBe('read_file');
		expect(events[2].data.root_cause).toBe('x');
	});
});
