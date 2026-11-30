<script lang="ts">
	import type { FinalAnswer } from '#lib/types';

	let { answer = null }: { answer?: FinalAnswer | null } = $props();

	function fileOf(e: Record<string, unknown>): string {
		return String(e.file ?? e.file_path ?? e.path ?? '');
	}
</script>

<div class="rounded-lg border border-slate-200 bg-white shadow-sm" data-testid="root-cause-view">
	<h2 class="border-b border-slate-200 px-4 py-3 text-lg font-semibold text-slate-800">Root cause &amp; suggested patch</h2>

	{#if !answer}
		<p class="px-4 py-6 text-sm text-slate-500" data-testid="empty">No result yet. Run an investigation.</p>
	{:else}
		<div class="space-y-4 p-4">
			<section>
				<h3 class="text-sm font-semibold uppercase tracking-wide text-slate-500">Root cause</h3>
				<p class="mt-1 text-slate-800" data-testid="root-cause">{answer.root_cause ?? 'Unknown'}</p>
			</section>

			{#if answer.summary}
				<section>
					<h3 class="text-sm font-semibold uppercase tracking-wide text-slate-500">Summary</h3>
					<p class="mt-1 text-slate-700" data-testid="summary">{answer.summary}</p>
				</section>
			{/if}

			{#if answer.evidence && answer.evidence.length}
				<section>
					<h3 class="text-sm font-semibold uppercase tracking-wide text-slate-500">Evidence</h3>
					<ul class="mt-1 space-y-1 text-sm text-slate-600" data-testid="evidence">
						{#each answer.evidence as ev, i (i)}
							<li>
								<code>{fileOf(ev as Record<string, unknown>)}</code>
								{#if ev.start_line != null}<span> :{ev.start_line}{ev.end_line != null ? `-${ev.end_line}` : ''}</span>{/if}
								{#if ev.note}<span> — {ev.note}</span>{/if}
							</li>
						{/each}
					</ul>
				</section>
			{/if}

			{#if answer.suggested_patch}
				<section>
					<h3 class="text-sm font-semibold uppercase tracking-wide text-slate-500">Suggested patch</h3>
					<pre class="mt-1 overflow-auto rounded bg-slate-900 p-3 text-xs text-slate-100" data-testid="suggested-patch"><code>{answer.suggested_patch}</code></pre>
				</section>
			{/if}
		</div>
	{/if}
</div>
