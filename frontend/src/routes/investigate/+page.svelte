<script lang="ts">
	import { page } from '$app/state';
	import { onMount } from 'svelte';

	import { listRepositories, streamInvestigation } from '#lib/api';
	import InvestigationConsole from '#lib/components/InvestigationConsole.svelte';
	import RootCauseView from '#lib/components/RootCauseView.svelte';
	import type { AgentEvent, FinalAnswer, Repository } from '#lib/types';

	let repositories = $state<Repository[]>([]);
	let repository_id = $state('');
	let bug_report = $state('');
	let title = $state('');

	let events = $state<AgentEvent[]>([]);
	let answer = $state<FinalAnswer | null>(null);
	let streaming = $state(false);
	let error = $state<string | null>(null);

	onMount(async () => {
		repository_id = page.url.searchParams.get('repository_id') ?? '';
		try {
			repositories = await listRepositories();
		} catch {
			repositories = [];
		}
	});

	async function run() {
		if (!repository_id || !bug_report.trim()) {
			error = 'Choose a repository and enter a bug report.';
			return;
		}
		events = [];
		answer = null;
		error = null;
		streaming = true;
		try {
			await streamInvestigation(
				{ repository_id, bug_report, title: title || null },
				(event) => {
					events = [...events, event];
					if (event.kind === 'final') {
						answer = {
							root_cause: (event.data.root_cause as string) ?? null,
							suggested_patch: (event.data.suggested_patch as string) ?? null,
							summary: (event.data.summary as string) ?? null,
							evidence: (event.data.evidence as FinalAnswer['evidence']) ?? [],
							raw: (event.data.raw as string) ?? null,
							iterations: event.data.iterations as number | undefined
						};
					}
					if (event.kind === 'error') error = String(event.data.message ?? 'agent error');
				}
			);
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			streaming = false;
		}
	}
</script>

<svelte:head><title>RepoPulse · Investigate</title></svelte:head>

<h1 class="mb-4 text-2xl font-bold text-slate-900">Investigation console</h1>

<form class="mb-6 space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" onsubmit={(e) => { e.preventDefault(); run(); }} data-testid="investigation-form">
	<label class="block text-sm font-medium text-slate-700">
		Repository
		<select class="mt-1 w-full rounded border border-slate-300 px-3 py-2" bind:value={repository_id} data-testid="repository_id" required>
			<option value="" disabled>Select a repository…</option>
			{#each repositories as repo (repo.id)}
				<option value={repo.id}>{repo.name}</option>
			{/each}
		</select>
	</label>

	<label class="block text-sm font-medium text-slate-700">
		Bug report
		<textarea class="mt-1 w-full rounded border border-slate-300 px-3 py-2" rows="4" bind:value={bug_report} data-testid="bug_report" required placeholder="Describe the bug or issue…"></textarea>
	</label>

	<label class="block text-sm font-medium text-slate-700">
		Title (optional)
		<input class="mt-1 w-full rounded border border-slate-300 px-3 py-2" bind:value={title} data-testid="title" />
	</label>

	<button class="rounded bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-50" type="submit" data-testid="run" disabled={streaming}>
		{streaming ? 'Investigating…' : 'Run investigation'}
	</button>
</form>

{#if error}<p class="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700" data-testid="error">{error}</p>{/if}

<div class="grid gap-6 lg:grid-cols-2">
	<InvestigationConsole {events} {streaming} />
	<RootCauseView {answer} />
</div>
