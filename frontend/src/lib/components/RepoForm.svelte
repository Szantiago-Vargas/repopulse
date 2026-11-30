<script lang="ts">
	import type { RepositoryCreate, RepositorySourceType } from '#lib/types';

	let {
		onregister = () => {},
		submitting = false
	}: {
		onregister?: (payload: RepositoryCreate) => void;
		submitting?: boolean;
	} = $props();

	let name = $state('');
	let source = $state('');
	let source_type = $state<RepositorySourceType>('git_url');
	let default_branch = $state('');
	let description = $state('');

	function submit(e: Event) {
		e.preventDefault();
		onregister({
			name: name.trim(),
			source: source.trim(),
			source_type,
			default_branch: default_branch.trim() || null,
			description: description.trim() || null
		});
		name = '';
		source = '';
		default_branch = '';
		description = '';
	}
</script>

<form class="space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" onsubmit={submit} data-testid="repo-form">
	<h2 class="text-lg font-semibold text-slate-800">Register repository</h2>

	<label class="block text-sm font-medium text-slate-700">
		Name
		<input
			class="mt-1 w-full rounded border border-slate-300 px-3 py-2"
			bind:value={name}
			data-testid="name"
			name="name"
			required
			placeholder="my-project"
		/>
	</label>

	<label class="block text-sm font-medium text-slate-700">
		Source
		<input
			class="mt-1 w-full rounded border border-slate-300 px-3 py-2"
			bind:value={source}
			data-testid="source"
			name="source"
			required
			placeholder="https://github.com/org/repo.git or /path/to/repo"
		/>
	</label>

	<label class="block text-sm font-medium text-slate-700">
		Source type
		<select class="mt-1 w-full rounded border border-slate-300 px-3 py-2" bind:value={source_type} data-testid="source_type" name="source_type">
			<option value="git_url">Git URL</option>
			<option value="local_path">Local path</option>
		</select>
	</label>

	<label class="block text-sm font-medium text-slate-700">
		Default branch
		<input class="mt-1 w-full rounded border border-slate-300 px-3 py-2" bind:value={default_branch} data-testid="default_branch" name="default_branch" placeholder="main" />
	</label>

	<label class="block text-sm font-medium text-slate-700">
		Description
		<input class="mt-1 w-full rounded border border-slate-300 px-3 py-2" bind:value={description} data-testid="description" name="description" placeholder="Optional" />
	</label>

	<button class="rounded bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-50" type="submit" data-testid="submit" disabled={submitting}>
		{submitting ? 'Registering…' : 'Register repository'}
	</button>
</form>
