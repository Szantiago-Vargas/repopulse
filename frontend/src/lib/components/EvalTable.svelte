<script lang="ts">
	import type { EvalRun } from '#lib/types';

	let { runs = [] }: { runs?: EvalRun[] } = $props();

	function pct(v: number | null | undefined): string {
		if (v == null) return '—';
		return `${(v * 100).toFixed(0)}%`;
	}
</script>

<div class="rounded-lg border border-slate-200 bg-white shadow-sm" data-testid="eval-table">
	<h2 class="border-b border-slate-200 px-4 py-3 text-lg font-semibold text-slate-800">Evaluation Harness</h2>

	{#if runs.length === 0}
		<p class="px-4 py-6 text-sm text-slate-500" data-testid="empty">No evaluation runs yet.</p>
	{:else}
		<div class="overflow-x-auto">
			<table class="w-full text-left text-sm">
				<thead class="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
					<tr>
						<th class="px-4 py-2">Run</th>
						<th class="px-4 py-2">Model</th>
						<th class="px-4 py-2 text-right">Total</th>
						<th class="px-4 py-2 text-right">Passed</th>
						<th class="px-4 py-2 text-right">Failed</th>
						<th class="px-4 py-2 text-right">Pass rate</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-slate-100">
					{#each runs as run (run.id)}
						<tr data-testid="eval-row">
							<td class="px-4 py-2 font-medium text-slate-800">{run.name}</td>
							<td class="px-4 py-2 text-slate-600">{run.model ?? '—'}</td>
							<td class="px-4 py-2 text-right">{run.total}</td>
							<td class="px-4 py-2 text-right text-emerald-600">{run.passed}</td>
							<td class="px-4 py-2 text-right text-red-600">{run.failed}</td>
							<td class="px-4 py-2 text-right font-semibold" data-testid="pass-rate">{pct(run.pass_rate)}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>

		{#each runs as run (run.id)}
			{#if run.results && run.results.length}
				<details class="border-t border-slate-100 px-4 py-2 text-xs">
					<summary class="cursor-pointer text-slate-600">{run.name} — per-case results</summary>
					<ul class="mt-2 space-y-1">
						{#each run.results as r (r.case_id)}
							<li data-testid="case-result" class={r.passed ? 'text-emerald-700' : 'text-red-700'}>
								{r.passed ? '✓' : '✗'} {r.case_id}
								(<span>target {r.target_file_identified ? '✓' : '✗'}</span>, <span>root cause {r.root_cause_identified ? '✓' : '✗'}</span>)
							</li>
						{/each}
					</ul>
				</details>
			{/if}
		{/each}
	{/if}
</div>
