<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { onMount } from 'svelte';

	import { indexRepository, listRepositories, registerRepository } from '#lib/api';
	import RepoForm from '#lib/components/RepoForm.svelte';
	import RepoList from '#lib/components/RepoList.svelte';
	import type { Repository, RepositoryCreate } from '#lib/types';

	let repositories = $state<Repository[]>([]);
	let submitting = $state(false);
	let error = $state<string | null>(null);
	let notice = $state<string | null>(null);

	async function load() {
		try {
			repositories = await listRepositories();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	onMount(load);

	async function onregister(payload: RepositoryCreate) {
		submitting = true;
		error = null;
		notice = null;
		try {
			await registerRepository(payload);
			notice = `Registered "${payload.name}".`;
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		} finally {
			submitting = false;
		}
	}

	async function onindex(repo: Repository) {
		notice = `Indexing "${repo.name}"…`;
		error = null;
		try {
			const stats = await indexRepository(repo.id);
			notice = `Indexed "${repo.name}": ${stats.chunks_indexed} chunks from ${stats.files_indexed} files.`;
			await load();
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
	}

	function oninvestigate(repo: Repository) {
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		goto(`${resolve('/investigate')}?repository_id=${encodeURIComponent(repo.id)}`);
	}
</script>

<svelte:head><title>RepoPulse · Repositories</title></svelte:head>

<h1 class="mb-4 text-2xl font-bold text-slate-900">Repo manager</h1>
<p class="mb-4 text-sm text-slate-600">Register a repository, index it, then run an investigation.</p>

{#if error}<p class="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700" data-testid="error">{error}</p>{/if}
{#if notice}<p class="mb-3 rounded bg-emerald-50 px-3 py-2 text-sm text-emerald-700" data-testid="notice">{notice}</p>{/if}

<div class="grid gap-6 lg:grid-cols-2">
	<RepoForm {onregister} {submitting} />
	<RepoList {repositories} {onindex} {oninvestigate} />
</div>
