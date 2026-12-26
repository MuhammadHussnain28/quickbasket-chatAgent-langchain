// The calls to our backend. The token goes in a header, never in the address.

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status; // 0 means: the backend could not be reached
  }
}

async function call(path, { method = 'GET', token, body } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers['Content-Type'] = 'application/json';

  let response;
  try {
    response = await fetch(path, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new ApiError(0, 'We cannot reach QuickBasket. Check your internet and try again.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const text = typeof data.detail === 'string' ? data.detail : 'That did not work. Please try again.';
    throw new ApiError(response.status, text);
  }
  return data;
}

export const login = (customerId, last4) =>
  call('/api/login', { method: 'POST', body: { customer_id: customerId, last4 } });

export const logout = (token) => call('/api/logout', { method: 'POST', token });

export const sendMessage = (token, chatId, message) =>
  call('/api/chat', { method: 'POST', token, body: { chat_id: chatId, message } });

export const getTickets = async (token) => (await call('/api/tickets', { token })).tickets;
