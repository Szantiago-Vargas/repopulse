import { describe, expect, it } from 'vitest';

import { drainSSE, parseSSEData, parseSSEFrame } from './sse';

describe('parseSSEFrame', () => {
	it('parses event + data', () => {
		const msg = parseSSEFrame('event: tool_call\ndata: {"name":"read_file"}');
		expect(msg).toEqual({ event: 'tool_call', data: '{"name":"read_file"}', id: undefined });
	});

	it('defaults event to message and joins multiline data', () => {
		const msg = parseSSEFrame('data: line1\ndata: line2');
		expect(msg?.event).toBe('message');
		expect(msg?.data).toBe('line1\nline2');
	});

	it('ignores comments and empty', () => {
		expect(parseSSEFrame(': keep-alive')).toBeNull();
		expect(parseSSEFrame('')).toBeNull();
	});
});

describe('drainSSE', () => {
	it('splits complete frames, keeps remainder', () => {
		const buf = 'event: start\ndata: {}\n\nevent: final\ndata: {"x":1}\n\npartial';
		const { messages, rest } = drainSSE(buf);
		expect(messages.map((m) => m.event)).toEqual(['start', 'final']);
		expect(rest).toBe('partial');
	});

	it('handles CRLF separators', () => {
		const { messages } = drainSSE('event: a\ndata: 1\r\n\r\n');
		expect(messages).toHaveLength(1);
		expect(messages[0].event).toBe('a');
	});
});

describe('parseSSEData', () => {
	it('parses json else returns string', () => {
		expect(parseSSEData({ event: 'x', data: '{"a":1}' })).toEqual({ a: 1 });
		expect(parseSSEData({ event: 'x', data: 'hello' })).toBe('hello');
	});
});
