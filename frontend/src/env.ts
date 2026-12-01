import { defineEnvVars } from '@sveltejs/kit/env';

export const variables = defineEnvVars({
	PUBLIC_API_BASE_URL: {
		public: true,
		// Optional: if unset (e.g. in CI), `api.ts` falls back to http://localhost:8000.
		schema: (value: string | undefined) => (value && value.length > 0 ? value : undefined)
	}
});
