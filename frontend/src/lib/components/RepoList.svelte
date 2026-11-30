<script lang="ts">
	import type { Repository } from '#lib/types';

	let {
		repositories = [],
		onindex = () => {},
		oninvestigate = () => {}
	}: {
		repositories?: Repository[];
		onindex?: (repo: Repository) => void;
		oninvestigate?: (repo: Repository) => void;
	} = $props();
</script>

<div class="rounded-lg border border-slate-200 bg-white shadow-sm" data-testid="repo-list">
	<h2 class="border-b border-slate-200 px-4 py-3 text-lg font-semibold text-slate-800">Repositories</h2>
	{#if repositories.length === 0}
		<p class="px-4 py-6 text-sm text-slate-500" data-testid="empty">No repositories yet. Register one above.</p>
	{:else}
		<ul class="divide-y divide-slate-100">
			{#each repositories as repo (repo.id)}
				<li class="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between" data-testid="repo-item">
					<div>
						<p class="font-medium text-slate-800">{repo.name}</p>
						<p class="text-xs text-slate-500 break-all">{repo.source}</p>
						<span class="mt-1 inline-block rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600" data-testid="status">{repo.status}</span>
					</div>
					<div class="flex gap-2">
						<button class="rounded border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50" data-testid="index" onclick={() => onindex(repo)}>
							Index
						</button>
						<button class="rounded bg-indigo-600 px-3 py-1.5 text-sm text-white hover:bg-indigo-700" data-testid="investigate" onclick={() => oninvestigate(repo)}>
							Investigate
						</button>
					</div>
				</li>
			{/each}
		</ul>
	{/if}
</div>
