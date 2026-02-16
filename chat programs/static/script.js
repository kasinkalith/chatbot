const chatBox = document.getElementById("chat-box");
const messageInput = document.getElementById("message");
const sendButton = document.getElementById("send");

// ✅ Add message with timestamp
function addMessage(message, isUser = false) {
  const msgDiv = document.createElement("div");
  msgDiv.classList.add("message", isUser ? "user" : "bot");

  const now = new Date();
  const timestamp = now.toLocaleString("en-IN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });

  msgDiv.innerHTML = `
    ${message}
    <span class="timestamp">${timestamp}</span>
  `;

  chatBox.appendChild(msgDiv);
  chatBox.scrollTop = chatBox.scrollHeight;
}

// ✅ Send message on button or Enter
sendButton.addEventListener("click", sendMessage);
messageInput.addEventListener("keypress", function (e) {
  if (e.key === "Enter") {
    e.preventDefault();
    sendMessage();
  }
});

function sendMessage() {
  const message = messageInput.value.trim();
  if (!message) return;

  addMessage(message, true); // user message
  messageInput.value = "";

  const typingEl = showTypingIndicator();

  fetch("/get", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  })
    .then(res => res.json())
    .then(data => {
      typingEl.remove();
      addMessage(data.reply); // bot reply
    })
    .catch(() => {
      typingEl.remove();
      addMessage("Error connecting to server.");
    });
}

// ✅ Upload PDF
function uploadPDF() {
  const file = document.getElementById("pdf-file").files[0];
  const formData = new FormData();
  formData.append("pdf", file);

  fetch("/upload_pdf", {
    method: "POST",
    body: formData,
  })
    .then(res => res.json())
    .then(data => addMessage(data.message))
    .catch(() => addMessage("PDF upload failed."));
}

// ✅ Clear chat history
function clearHistory() {
  fetch("/clear", { method: "POST" }).then(() => {
    chatBox.innerHTML = "";
  });
}

// ✅ Clear uploaded PDF
function clearPDF() {
  fetch("/clear_pdf", { method: "POST" })
    .then(res => res.json())
    .then(data => {
      addMessage(data.message);
      document.getElementById("pdf-file").value = "";
    })
    .catch(() => addMessage("Failed to clear PDF."));
}

// ✅ Voice input
function startVoice() {
  const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();
  recognition.lang = "en-US";
  recognition.start();

  recognition.onresult = function (event) {
    const transcript = event.results[0][0].transcript;
    messageInput.value = transcript;
    sendMessage();
  };
}

// ✅ Load chat history
window.onload = function () {
  fetch("/history")
    .then(res => res.json())
    .then(data => {
      data.history.forEach(entry =>
        addMessage(entry.message, entry.sender === "user")
      );
    });
};

// ✅ Typing indicator
function showTypingIndicator() {
  const typing = document.createElement("div");
  typing.className = "message bot typing-indicator";
  typing.innerText = "Bot is typing...";
  chatBox.appendChild(typing);
  typing.scrollIntoView();
  return typing;
}
