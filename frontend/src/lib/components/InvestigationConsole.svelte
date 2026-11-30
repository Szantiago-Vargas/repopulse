<script lang="ts">
	import type { AgentEvent } from '#lib/types';

	let { events = [], streaming = false }: { events?: AgentEvent[]; streaming?: boolean } = $props();

	function toolName(e: AgentEvent): string {
		return typeof e.data.name === 'string' ? e.data.name : '';
	}
	function snippet(e: AgentEvent): string {
		const c = e.data.content ?? e.data.message ?? '';
		if (typeof c === 'string') return c;
		try {
			return JSON.stringify(e.data);
		} catch {
			return '';
		}
	}
</script>

<div class="rounded-lg border border-slate-200 bg-white shadow-sm" data-testid="investigation-console">
	<div class="flex items-center justify-between border-b border-slate-200 px-4 py-3">
		<h2 class="text-lg font-semibold text-slate-800">Live investigation</h2>
		<span class="text-xs" class:text-emerald-600={streaming} class:text-slate-400={!streaming} data-testid="status">
			{streaming ? 'streaming…' : 'idle'}
		</span>
	</div>

	{#if events.length === 0}
		<p class="px-4 py-6 text-sm text-slate-500" data-testid="empty">No agent steps yet.</p>
	{:else}
		<ol class="max-h-[28rem] space-y-1 overflow-auto px-4 py-3 font-mono text-xs">
			{#each events as event, i (i)}
				<li data-testid="event" data-kind={event.kind} class="rounded border border-slate-100 bg-slate-50 p-2">
					<span class="font-semibold text-indigo-700">{event.kind}</span>
					{#if event.kind === 'tool_call'}
						<span class="text-emerald-700"> {toolName(event)}</span>
					{/if}
					{#if event.kind === 'tool_result'}
						<span class="text-emerald-700"> {toolName(event)}</span>
					{/if}
					{#if snippet(event)}
						<span class="text-slate-600"> {snippet(event)}</span>
					{/if}
				</li>
			{/each}
		</ol>
	{/if}
</div>
