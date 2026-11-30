/** Shared TypeScript types matching the RepoPulse backend API. */

export type RepositorySourceType = 'git_url' | 'local_path';
export type RepositoryStatus = 'registered' | 'indexing' | 'indexed' | 'error';

export interface Repository {
	id: string;
	name: string;
	source: string;
	source_type: RepositorySourceType;
	description?: string | null;
	default_branch?: string | null;
	local_path?: string | null;
	status: RepositoryStatus;
	created_at: string;
	updated_at: string;
}

export interface RepositoryCreate {
	name: string;
	source: string;
	source_type?: RepositorySourceType;
	description?: string | null;
	default_branch?: string | null;
}

export interface IndexStats {
	repository_id: string;
	files_scanned: number;
	files_indexed: number;
	chunks_indexed: number;
	embeddings_generated: number;
}

export type AgentEventKind = 'start' | 'reasoning' | 'tool_call' | 'tool_result' | 'final' | 'error';

export interface AgentEvent {
	kind: AgentEventKind;
	data: Record<string, unknown>;
}

export interface Evidence {
	file?: string;
	file_path?: string;
	start_line?: number;
	end_line?: number;
	note?: string;
}

export interface FinalAnswer {
	root_cause: string | null;
	suggested_patch: string | null;
	summary: string | null;
	evidence: Evidence[];
	raw?: string | null;
	iterations?: number;
	truncated?: boolean;
}

export interface EvalCaseResult {
	case_id: string;
	passed: boolean;
	target_file_identified: boolean;
	root_cause_identified: boolean;
	error?: string | null;
}

export interface EvalRun {
	id: string;
	name: string;
	dataset_version?: string | null;
	model?: string | null;
	total: number;
	passed: number;
	failed: number;
	pass_rate: number | null;
	metrics?: Record<string, number> | null;
	results?: EvalCaseResult[] | null;
	created_at: string;
}
