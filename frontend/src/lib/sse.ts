/** Minimal Server-Sent Events parser for `event:` + `data:` frames. */

export interface SSEMessage {
	event: string;
	data: string;
	id?: string;
}

/** Parse a complete SSE frame block (separated by blank lines). */
export function parseSSEFrame(frame: string): SSEMessage | null {
	const lines = frame.split(/\r?\n/);
	let event = 'message';
	let data = '';
	let id: string | undefined;
	for (const line of lines) {
		if (line === '' || line.startsWith(':')) continue;
		const idx = line.indexOf(':');
		const field = idx === -1 ? line : line.slice(0, idx);
		let value = idx === -1 ? '' : line.slice(idx + 1);
		if (value.startsWith(' ')) value = value.slice(1);
		if (field === 'event') event = value;
		else if (field === 'data') data += (data ? '\n' : '') + value;
		else if (field === 'id') id = value;
	}
	if (data === '' && event === 'message') return null;
	return { event, data, id };
}

/** Split a growing buffer into complete frames; returns [messages, rest]. */
export function drainSSE(buffer: string): { messages: SSEMessage[]; rest: string } {
	const messages: SSEMessage[] = [];
	// frames separated by blank line (\n\n or \r\n\r\n)
	const parts = buffer.split(/\r?\n\r?\n/);
	const rest = parts.pop() ?? '';
	for (const part of parts) {
		const msg = parseSSEFrame(part);
		if (msg) messages.push(msg);
	}
	return { messages, rest };
}

/** Try to parse `data` as JSON. */
export function parseSSEData<T = unknown>(msg: SSEMessage): T | string {
	try {
		return JSON.parse(msg.data) as T;
	} catch {
		return msg.data;
	}
}
