// Turns messages and tickets into page elements.
// Text is only ever added as text, so HTML inside an answer can never run.

const STATUS_WORDS = {
  open: 'Open',
  in_progress: 'In progress',
  waiting_on_customer: 'Waiting for you',
  resolved: 'Solved',
  closed: 'Closed',
};
const LIST_LINE = /^\s*(?:[-*•]|(\d+)[.)])\s+(.*)$/;
const URGENT = 'Your message is marked as urgent.';
const TICKET_ENDING = /\s*(?:Your message is marked as urgent\.\s*)?Ticket T-\d+ \([^)]*\)\. Our team replies within 24 hours\.\s*$/;
const FROM_ENDING = /\s*\*{0,2}\(?(?:From|Sources?):[^\n]*$/;

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  return element;
}

// Adds a line of text, with **bold** parts as real bold.
function addInline(parent, text) {
  text.split(/\*\*(.+?)\*\*/).forEach((part, index) => {
    if (part) parent.append(index % 2 ? make('strong', '', part) : part);
  });
}

// Understands the little formatting an answer uses: paragraphs, lists and bold.
function addText(parent, text) {
  let list = null;
  for (const line of text.split('\n')) {
    const item = line.match(LIST_LINE);
    if (item) {
      const tag = item[1] ? 'ol' : 'ul';
      if (list?.localName !== tag) {
        list = make(tag);
        list.dir = 'auto';
        parent.append(list);
      }
      addInline(list.appendChild(make('li')), item[2]);
    } else if (line.trim()) {
      list = null;
      const paragraph = make('p');
      paragraph.dir = 'auto';
      addInline(paragraph, line.trim().replace(/^#+\s*/, ''));
      parent.append(paragraph);
    }
  }
}

function sourcesElement(sources) {
  const box = make('div', 'sources');
  box.append(make('p', '', 'From our help center:'));
  const list = box.appendChild(make('ul'));
  for (const source of sources) {
    const [title, heading] = source.split(' › ');
    const item = list.appendChild(make('li'));
    item.append(make('strong', '', title), heading ? `, ${heading}` : '');
  }
  return box;
}

export function slipElement(ticket, urgent) {
  const slip = make('div', 'slip');
  slip.append(make('p', 'slip__number', ticket.ticket_id));
  const text = slip.appendChild(make('div', 'slip__text'));
  const status = STATUS_WORDS[ticket.status] ?? ticket.status;
  text.append(make('strong', '', urgent ? `${status}, marked as urgent` : status));
  text.append(make('span', '', 'Our team replies within 24 hours.'));
  return slip;
}

export function messageElement(message, onRetry) {
  const item = make('li', `message message--${message.who}`);
  if (message.who === 'customer') {
    item.dir = 'auto';
    item.textContent = message.text;
    return item;
  }
  if (message.who === 'problem') {
    item.append(make('p', '', message.text));
    if (onRetry) {
      const button = make('button', 'btn btn--paper', 'Try again');
      button.type = 'button';
      button.addEventListener('click', onRetry);
      item.append(button);
    }
    return item;
  }
  // The slip and the source list already say these things.
  let text = message.text;
  if (message.ticket) text = text.replace(TICKET_ENDING, '');
  if (message.sources.length) text = text.replace(FROM_ENDING, '');
  addText(item, text);
  if (message.sources.length) item.append(sourcesElement(message.sources));
  if (message.ticket) item.append(slipElement(message.ticket, message.text.includes(URGENT)));
  return item;
}

function ticketElement(ticket) {
  const done = ticket.status === 'resolved' || ticket.status === 'closed';
  const item = make('li', done ? 'ticket ticket--done' : 'ticket');
  const top = item.appendChild(make('div', 'ticket__top'));
  top.append(make('h3', '', ticket.ticket_id));
  top.append(make('p', 'ticket__status', STATUS_WORDS[ticket.status] ?? ticket.status));
  item.append(make('p', '', ticket.summary));
  if (ticket.order_id) item.append(make('p', 'ticket__order', `Order ${ticket.order_id}`));
  if (ticket.staff_reply) {
    const reply = item.appendChild(make('div', 'ticket__reply'));
    reply.dir = 'auto';
    reply.append(make('strong', '', 'Our team wrote'), ticket.staff_reply);
  }
  return item;
}

export function ticketsElement(tickets) {
  if (!tickets.length) {
    const note = make('div', 'tickets__note');
    note.append(make('p', '', 'No tickets yet. When our team has to look at something, it gets a number here.'));
    return note;
  }
  const list = make('ul');
  list.append(...tickets.toReversed().map(ticketElement)); // newest first
  return list;
}

export function ticketsProblem(text, onRetry) {
  const note = make('div', 'tickets__note');
  note.append(make('p', '', text));
  const button = make('button', 'textlink', 'Try again');
  button.type = 'button';
  button.addEventListener('click', onRetry);
  note.append(button);
  return note;
}
