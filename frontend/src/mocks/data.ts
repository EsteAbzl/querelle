export interface User {
  id: string
  username: string
}

export interface Server {
  id: string
  name: string
}

export interface Channel {
  id: string
  server_id: string
  name: string
}

export interface Member {
  user_id: string
  username: string
  role: 'admin' | 'user'
}

export interface Message {
  id: string
  server_id: string
  channel_id: string
  author_id: string
  author_username: string
  content: string
  created_at: string
}

const LOREM =
  'Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.'

export const currentUser: User = { id: 'u3', username: 'Pseudo3' }

export const server: Server = { id: 's1', name: 'MonServeur' }

export const channels: Channel[] = [
  { id: 'c1', server_id: 's1', name: 'general' },
  { id: 'c2', server_id: 's1', name: 'spam' },
]

export const members: Member[] = [
  { user_id: 'u1', username: 'Pseudo1', role: 'admin' },
  { user_id: 'u2', username: 'Pseudo2', role: 'user' },
  { user_id: 'u3', username: 'Pseudo3', role: 'user' },
]

const authors = members.map((m) => ({ id: m.user_id, username: m.username }))
const start = Date.parse('2026-12-09T11:00:00Z')

export const messages: Message[] = Array.from({ length: 20 }, (_, i) => {
  const author = authors[i % authors.length]!
  return {
    id: `m${i + 1}`,
    server_id: 's1',
    channel_id: 'c1',
    author_id: author.id,
    author_username: author.username,
    content: i % 4 === 2 ? 'oui' : LOREM,
    created_at: new Date(start + i * 4 * 60_000).toISOString(),
  }
})
