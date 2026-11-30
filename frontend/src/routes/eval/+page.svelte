<script lang="ts">
	import { onMount } from 'svelte';

	import { listEvalRuns } from '#lib/api';
	import EvalTable from '#lib/components/EvalTable.svelte';
	import type { EvalRun } from '#lib/types';

	let runs = $state<EvalRun[]>([]);
	let error = $state<string | null>(null);

	onMount(async () => {
		try {
			runs = await listEvalRuns();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	});
</script>

<svelte:head><title>RepoPulse · Evaluation</title></svelte:head>

<h1 class="mb-4 text-2xl font-bold text-slate-900">Evaluation Harness</h1>
<p class="mb-4 text-sm text-slate-600">Pass/fail metrics from benchmark runs (`eval_runs`).</p>

{#if error}<p class="mb-3 rounded bg-amber-50 px-3 py-2 text-sm text-amber-700" data-testid="error">Could not load runs: {error}</p>{/if}

<EvalTable {runs} />
