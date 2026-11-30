import { expect, test } from '@playwright/test';

test('repo manager renders and registering a repository calls the backend', async ({ page }) => {
	// Mock backend so the E2E test is hermetic.
	await page.route('**/repositories', async (route) => {
		if (route.request().method() === 'GET') {
			await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
		} else if (route.request().method() === 'POST') {
			await route.fulfill({
				status: 201,
				contentType: 'application/json',
				body: JSON.stringify({
					id: '11111111-1111-1111-1111-111111111111',
					name: 'e2e-repo',
					source: 'https://github.com/example/e2e.git',
					source_type: 'git_url',
					status: 'registered',
					created_at: new Date().toISOString(),
					updated_at: new Date().toISOString()
				})
			});
		} else {
			await route.fallback();
		}
	});

	await page.goto('/');

	// Repo manager renders
	await expect(page.getByRole('heading', { name: 'Repo manager' })).toBeVisible();
	await expect(page.getByTestId('repo-form')).toBeVisible();
	await expect(page.getByTestId('repo-list')).toBeVisible();

	// Register a repository
	await page.getByTestId('name').fill('e2e-repo');
	await page.getByTestId('source').fill('https://github.com/example/e2e.git');
	await page.getByTestId('submit').click();

	await expect(page.getByTestId('notice')).toBeVisible();
});
