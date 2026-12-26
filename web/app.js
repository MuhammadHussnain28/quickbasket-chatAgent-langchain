// What happens when the customer logs in, writes, starts a new chat or logs out.
import { getTickets, login, logout, sendMessage } from './api.js';
import { messageElement, ticketsElement, ticketsProblem } from './render.js';

const STORAGE_KEY = 'quickbasket';
const MAX_CHARS = 1000;
const SLOW_AFTER_MS = 12_000;
const TICKETS_EVERY_MS = 20_000;
const PERSON_MESSAGE = 'I want to talk to a real person';

const byId = (id) => document.getElementById(id);
const app = byId('app-screen');
const log = byId('log');
const input = byId('message');

let session = null; // { token, name, chatId, messages }
let waiting = false;
let lastTickets = '';

// ---------- Session: kept only in this tab, forgotten on log out ----------

function save() {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
}

function newChatId() {
  const bytes = crypto.getRandomValues(new Uint8Array(12));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

function endSession(message = '') {
  session = null;
  waiting = false;
  lastTickets = '';
  sessionStorage.removeItem(STORAGE_KEY);
  byId('messages').replaceChildren();
  byId('tickets').replaceChildren();
  byId('login-form').reset();
  input.value = '';
  showLogin(message);
}

// ---------- Login ----------

function showLogin(message = '') {
  app.hidden = true;
  byId('login-screen').hidden = false;
  byId('login-message').textContent = message;
  byId('customer-id').focus();
}

function loginProblem(field, message) {
  byId('login-message').textContent = message;
  for (const id of ['customer-id', 'last4']) byId(id).removeAttribute('aria-invalid');
  if (field) {
    byId(field).setAttribute('aria-invalid', 'true');
    byId(field).focus();
  }
}

byId('login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const customerId = byId('customer-id').value.trim();
  const last4 = byId('last4').value.trim();
  if (!customerId) return loginProblem('customer-id', 'Please enter your customer ID, like C-101.');
  if (!/^\d{4}$/.test(last4)) return loginProblem('last4', 'Please enter the last 4 digits of your phone number.');

  const button = byId('login-button');
  button.disabled = true;
  button.textContent = 'Logging in';
  loginProblem(null, '');
  try {
    const { token, name } = await login(customerId, last4);
    session = { token, name, chatId: newChatId(), messages: [] };
    save();
    history.replaceState(null, '', '#chat');
    showApp();
  } catch (error) {
    loginProblem(error.status === 401 ? 'last4' : null, error.message);
  } finally {
    button.disabled = false;
    button.textContent = 'Log in';
  }
});

byId('logout-button').addEventListener('click', () => {
  logout(session.token).catch(() => {}); // the browser forgets the session in any case
  endSession();
});

// ---------- Chat ----------

function showApp() {
  byId('login-screen').hidden = true;
  app.hidden = false;
  byId('customer-name').textContent = session.name;
  byId('welcome-title').textContent = `Salaam, ${session.name.split(' ')[0]}`;
  byId('tickets').replaceChildren(Object.assign(document.createElement('div'), { className: 'skeleton' }));
  showView();
  showMessages();
  refreshTickets();
  if (matchMedia('(hover: hover)').matches) input.focus(); // no keyboard popping up on phones
}

function showMessages() {
  const items = session.messages.map((message) => messageElement(message));
  byId('messages').replaceChildren(...items);
  byId('welcome').hidden = items.length > 0;
  log.scrollTop = log.scrollHeight;
  setWaiting(waiting);
}

function addMessage(message, onRetry) {
  // A problem note is only shown, not saved: after a refresh it would make no sense.
  if (message.who !== 'problem') {
    session.messages.push(message);
    save();
  }
  byId('welcome').hidden = true;
  const element = messageElement(message, onRetry);
  byId('messages').append(element);
  // Show a long answer from its start.
  const top = message.who === 'answer' ? element.previousElementSibling ?? element : element;
  log.scrollTo({ top: top.offsetTop - log.offsetTop - 24 });
}

function setWaiting(value) {
  waiting = value;
  for (const id of ['send-button', 'person-button']) byId(id).disabled = value;
  byId('new-chat-button').disabled = value || !session?.messages.length;
  byId('typing').hidden = !value;
  byId('typing').textContent = value ? 'QuickBasket is typing…' : '';
}

async function ask(text) {
  const asked = session; // the customer could log out while we wait
  setWaiting(true);
  log.scrollTop = log.scrollHeight;
  const slow = setTimeout(() => {
    byId('typing').textContent = 'Still checking for you. This can take up to a minute…';
  }, SLOW_AFTER_MS);
  try {
    const { reply, sources, ticket } = await sendMessage(asked.token, asked.chatId, text);
    if (session !== asked) return;
    setWaiting(false);
    addMessage({ who: 'answer', text: reply, sources, ticket });
    if (ticket) refreshTickets();
  } catch (error) {
    if (session !== asked) return;
    setWaiting(false);
    if (error.status === 401) return endSession('Your session has ended. Please log in again.');
    const retry = () => {
      byId('messages').lastElementChild.remove();
      ask(text);
    };
    addMessage({ who: 'problem', text: error.message }, retry);
  } finally {
    clearTimeout(slow);
  }
}

function send(text) {
  if (waiting || !text.trim()) return;
  document.querySelector('.message--problem')?.remove();
  addMessage({ who: 'customer', text: text.trim() });
  ask(text.trim());
}

function checkLength() {
  const extra = input.value.length - MAX_CHARS;
  const note = byId('message-note');
  note.classList.toggle('is-error', extra > 0);
  input.toggleAttribute('aria-invalid', false);
  if (extra > 0) {
    input.setAttribute('aria-invalid', 'true');
    note.textContent = `Too long by ${extra} characters. Please shorten it.`;
  } else {
    note.textContent = extra > -100 ? `${-extra} characters left` : '';
  }
  return extra <= 0;
}

input.addEventListener('input', checkLength);
input.addEventListener('keydown', (event) => {
  // isComposing: Enter can also finish a word in an Urdu keyboard.
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    byId('composer').requestSubmit();
  }
});

byId('composer').addEventListener('submit', (event) => {
  event.preventDefault();
  if (waiting || !input.value.trim() || !checkLength()) return input.focus();
  send(input.value);
  input.value = '';
  checkLength();
  input.focus();
});

byId('starters').addEventListener('click', (event) => {
  if (event.target.matches('button')) send(event.target.textContent);
});
byId('person-button').addEventListener('click', () => send(PERSON_MESSAGE));
byId('new-chat-button').addEventListener('click', () => {
  session.chatId = newChatId();
  session.messages = [];
  save();
  showMessages();
  input.focus();
});

// ---------- Tickets ----------

async function refreshTickets() {
  const asked = session;
  if (!asked) return;
  try {
    const tickets = await getTickets(asked.token);
    if (session !== asked) return;
    const now = JSON.stringify(tickets);
    if (now === lastTickets) return; // nothing new: do not disturb the reader
    lastTickets = now;
    byId('tickets').replaceChildren(ticketsElement(tickets));
  } catch (error) {
    if (session !== asked) return;
    if (error.status === 401) return endSession('Your session has ended. Please log in again.');
    lastTickets = '';
    byId('tickets').replaceChildren(ticketsProblem(error.message, refreshTickets));
  }
}

// A reply from our team appears by itself: every few seconds, and at once when
// the customer comes back to this tab. A hidden tab asks nothing.
function refreshIfVisible() {
  if (session && !waiting && document.visibilityState === 'visible') refreshTickets();
}
setInterval(refreshIfVisible, TICKETS_EVERY_MS);
document.addEventListener('visibilitychange', refreshIfVisible);

// ---------- Tabs on a phone: the address remembers which one is open ----------

function showView() {
  const view = location.hash === '#tickets' ? 'tickets' : 'chat';
  app.dataset.view = view;
  for (const name of ['chat', 'tickets']) {
    byId(`tab-${name}`).toggleAttribute('aria-current', false);
    if (name === view) byId(`tab-${name}`).setAttribute('aria-current', 'page');
  }
}
addEventListener('hashchange', showView);

// ---------- Start ----------

session = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? 'null');
if (session) showApp();
else showLogin();
