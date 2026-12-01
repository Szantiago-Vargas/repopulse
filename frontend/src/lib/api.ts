/** Backend API client (fetch + SSE streaming). */

import { PUBLIC_API_BASE_URL } from '$app/env/public';

import { drainSSE, parseSSEData } from './sse';
import type {
	AgentEvent,
	AgentEventKind,
	EvalRun,
	IndexStats,
	Repository,
	RepositoryCreate
} from './types';

export const API_BASE_URL = (PUBLIC_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

async function jsonOrThrow<T>(resp: Response): Promise<T> {
	if (!resp.ok) {
		const text = await resp.text().catch(() => '');
		throw new Error(`${resp.status} ${resp.statusText}: ${text}`);
	}
	return (await resp.json()) as T;
}

export async function listRepositories(): Promise<Repository[]> {
	const resp = await fetch(`${API_BASE_URL}/repositories`);
	return jsonOrThrow<Repository[]>(resp);
}

export async function getRepository(id: string): Promise<Repository> {
	const resp = await fetch(`${API_BASE_URL}/repositories/${encodeURIComponent(id)}`);
	return jsonOrThrow<Repository>(resp);
}

export async function registerRepository(payload: RepositoryCreate): Promise<Repository> {
	const resp = await fetch(`${API_BASE_URL}/repositories`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(payload)
	});
	return jsonOrThrow<Repository>(resp);
}

export async function indexRepository(id: string): Promise<IndexStats> {
	const resp = await fetch(`${API_BASE_URL}/repositories/${encodeURIComponent(id)}/index`, { method: 'POST' });
	return jsonOrThrow<IndexStats>(resp);
}

export async function listEvalRuns(): Promise<EvalRun[]> {
	const resp = await fetch(`${API_BASE_URL}/eval-runs`);
	return jsonOrThrow<EvalRun[]>(resp);
}

export interface InvestigationCreate {
	repository_id: string;
	bug_report: string;
	title?: string | null;
	max_iterations?: number;
}

/**
 * POST /investigations and stream agent steps via SSE.
 * `onEvent` is called for each parsed event. Returns when the stream ends.
 */
export async function streamInvestigation(
	payload: InvestigationCreate,
	onEvent: (event: AgentEvent) => void,
	signal?: AbortSignal
): Promise<void> {
	const resp = await fetch(`${API_BASE_URL}/investigations`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
		body: JSON.stringify(payload),
		signal
	});
	if (!resp.ok || !resp.body) {
		const text = await resp.text().catch(() => '');
		throw new Error(`${resp.status} ${resp.statusText}: ${text}`);
	}

	const reader = resp.body.getReader();
	const decoder = new TextDecoder();
	let buffer = '';

	for (;;) {
		const { done, value } = await reader.read();
		if (done) break;
		buffer += decoder.decode(value, { stream: true });
		const { messages, rest } = drainSSE(buffer);
		buffer = rest;
		for (const msg of messages) {
			onEvent({ kind: msg.event as AgentEventKind, data: asRecord(parseSSEData(msg)) });
		}
	}
	// flush trailing frame
	if (buffer.trim()) {
		const { messages } = drainSSE(buffer + '\n\n');
		for (const msg of messages) onEvent({ kind: msg.event as AgentEventKind, data: asRecord(parseSSEData(msg)) });
	}
}

function asRecord(v: unknown): Record<string, unknown> {
	return typeof v === 'object' && v !== null ? (v as Record<string, unknown>) : { value: v };
}
