<script lang="ts">
	import '../app.css';
	import { resolve } from '$app/paths';
	let { children } = $props();
</script>

<div class="min-h-screen bg-slate-50 text-slate-900">
	<nav class="border-b border-slate-200 bg-white">
		<div class="mx-auto flex max-w-5xl flex-wrap items-center gap-4 px-4 py-3">
			<a href={resolve("/")} class="font-semibold text-indigo-700">RepoPulse</a>
			<a href={resolve("/")} class="text-sm text-slate-600 hover:text-slate-900">Repo manager</a>
			<a href={resolve("/investigate")} class="text-sm text-slate-600 hover:text-slate-900">Investigate</a>
			<a href={resolve("/eval")} class="text-sm text-slate-600 hover:text-slate-900">Evaluation</a>
		</div>
	</nav>
	<main class="mx-auto max-w-5xl px-4 py-6">{@render children()}</main>
</div>
