import MessageBubble, { QuestionBubble } from './MessageBubble.jsx'

export default function ChatWindow({ exchanges, activeKey }) {
  return (
    <section className="chat" aria-label="Conversation">
      {exchanges.map((x, i) => (
        <div className="exchange" key={i}>
          <QuestionBubble question={x.question} />
          <MessageBubble status={x.status} body={x.body} activeKey={i === 0 ? activeKey : undefined} />
        </div>
      ))}
    </section>
  )
}
