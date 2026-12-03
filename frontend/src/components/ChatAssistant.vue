<template>
  <!-- Floating AI placement assistant (RAG chatbot) -->
  <div class="chat-assistant">
    <button v-if="!open" class="btn btn-primary rounded-pill shadow-lg px-4 py-2 chat-toggle" @click="open = true">
      <i class="fas fa-robot me-2"></i>Ask AI
    </button>

    <div v-else class="card shadow-lg chat-panel">
      <div class="card-header d-flex justify-content-between align-items-center bg-primary text-white">
        <span><i class="fas fa-robot me-2"></i>Placement Assistant</span>
        <div class="d-flex gap-2">
          <button class="btn btn-sm btn-link text-white p-0" title="Clear chat" @click="clearChat"><i class="fas fa-trash-alt"></i></button>
          <button class="btn btn-sm btn-link text-white p-0" title="Close" @click="open = false"><i class="fas fa-times"></i></button>
        </div>
      </div>

      <div class="card-body chat-messages" ref="messagesBox">
        <div v-if="messages.length === 0" class="text-muted small">
          <p class="mb-2">Hi! I can answer questions about drives, eligibility, your applications and the placement process.</p>
          <div class="d-flex flex-wrap gap-1">
            <button v-for="s in suggestions" :key="s" class="btn btn-sm btn-outline-primary rounded-pill" @click="send(s)">{{ s }}</button>
          </div>
        </div>

        <div v-for="(m, i) in messages" :key="i" :class="['mb-3 d-flex', m.role === 'user' ? 'justify-content-end' : 'justify-content-start']">
          <div :class="['chat-bubble', m.role === 'user' ? 'bg-primary text-white' : (m.error ? 'bg-danger bg-opacity-10 text-danger' : 'bg-light')]">
            <div class="chat-text">{{ m.content }}</div>
            <div v-if="m.sources && m.sources.length" class="mt-2 d-flex flex-wrap gap-1">
              <button v-for="src in m.sources" :key="src.id"
                      class="btn btn-sm btn-outline-secondary py-0 px-2 source-chip"
                      :disabled="src.type === 'guide'"
                      :title="src.type === 'guide' ? 'From the placement guide' : 'Open in portal'"
                      @click="$emit('open-source', src)">
                {{ src.id }} · {{ src.title }}
              </button>
            </div>
            <div v-if="m.mode === 'retrieval_only'" class="small text-muted mt-1">AI answers are off; showing search results.</div>
          </div>
        </div>

        <div v-if="loading" class="text-muted small"><i class="fas fa-spinner fa-spin me-1"></i>Thinking...</div>
      </div>

      <div class="card-footer bg-white">
        <form class="d-flex gap-2" @submit.prevent="send(input)">
          <input v-model="input" class="form-control form-control-sm" maxlength="1000" placeholder="Ask about drives, eligibility..." :disabled="loading">
          <button class="btn btn-sm btn-primary" type="submit" :disabled="loading || !input.trim()"><i class="fas fa-paper-plane"></i></button>
        </form>
        <div class="text-muted mt-1" style="font-size: 0.7rem;">AI answers can be wrong. Check important details on the drive page.</div>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
import { API_URL } from '@/config'

export default {
  name: 'ChatAssistant',
  props: { token: { type: String, required: true } },
  emits: ['open-source'],
  data() {
    return {
      open: false,
      input: '',
      loading: false,
      messages: [], // { role, content, sources?, mode?, error? }
      suggestions: [
        'Which drives am I eligible for?',
        'What skills should I add for the best-matching drive?',
        'What is the status of my applications?',
        'How is the match score calculated?'
      ]
    }
  },
  methods: {
    async send(text) {
      const question = (text || '').trim()
      if (!question || this.loading) return
      // Only answered Q&A pairs go back as history (skip failed questions and their errors)
      const history = []
      this.messages.forEach((m, i) => {
        const next = this.messages[i + 1]
        if (m.error || (m.role === 'user' && (!next || next.error))) return
        history.push({ role: m.role, content: m.content })
      })
      this.messages.push({ role: 'user', content: question })
      this.input = ''
      this.loading = true
      this.scrollDown()
      try {
        const res = await axios.post(`${API_URL}/api/chat/ask`, { message: question, history }, {
          headers: { 'Authentication-Token': this.token }
        })
        this.messages.push({ role: 'assistant', content: res.data.answer, sources: res.data.sources, mode: res.data.mode })
      } catch (e) {
        this.messages.push({ role: 'assistant', error: true, content: e.response?.data?.message || 'Could not reach the assistant. Please try again.' })
      } finally {
        this.loading = false
        this.scrollDown()
      }
    },
    clearChat() {
      this.messages = []
    },
    scrollDown() {
      this.$nextTick(() => {
        const box = this.$refs.messagesBox
        if (box) box.scrollTop = box.scrollHeight
      })
    }
  }
}
</script>

<style scoped>
.chat-assistant { position: fixed; right: 24px; bottom: 24px; z-index: 1050; }
.chat-panel { width: 380px; max-width: calc(100vw - 32px); height: 540px; max-height: calc(100vh - 48px); display: flex; flex-direction: column; }
.chat-messages { overflow-y: auto; flex: 1; }
.chat-bubble { max-width: 85%; padding: 8px 12px; border-radius: 12px; font-size: 0.9rem; }
.chat-text { white-space: pre-wrap; word-break: break-word; }
.source-chip { font-size: 0.7rem; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
