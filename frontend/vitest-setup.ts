import '@testing-library/jest-dom/vitest';

(globalThis as { __sveltekit_dev?: { env: Record<string, string> } }).__sveltekit_dev = {
	env: { PUBLIC_API_BASE_URL: 'http://localhost:8000' }
};
