(() => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const transcript = document.querySelector("[data-voice-transcript]");
  const status = document.querySelector("[data-voice-status]");
  const startButton = document.querySelector("[data-voice-start]");
  const stopButton = document.querySelector("[data-voice-stop]");
  const readButton = document.querySelector("[data-voice-read]");

  if (!transcript || !status || !startButton || !stopButton || !readButton) {
    return;
  }

  const setStatus = (label) => {
    status.textContent = label;
  };

  const updateReadState = () => {
    readButton.disabled = !transcript.value.trim() || !("speechSynthesis" in window);
  };

  transcript.addEventListener("input", updateReadState);

  if (!SpeechRecognition) {
    startButton.disabled = true;
    stopButton.disabled = true;
    setStatus("Taleopptak støttes ikke");
    updateReadState();
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.lang = "nb-NO";
  recognition.continuous = true;
  recognition.interimResults = true;

  let committedTranscript = "";

  recognition.addEventListener("start", () => {
    startButton.disabled = true;
    stopButton.disabled = false;
    setStatus("Lytter");
  });

  recognition.addEventListener("end", () => {
    startButton.disabled = false;
    stopButton.disabled = true;
    setStatus("Inaktiv");
    updateReadState();
  });

  recognition.addEventListener("error", (event) => {
    setStatus(event.error === "not-allowed" ? "Mikrofon blokkert" : "Taleopptak feilet");
  });

  recognition.addEventListener("result", (event) => {
    let interimTranscript = "";
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const phrase = event.results[index][0].transcript;
      if (event.results[index].isFinal) {
        committedTranscript = `${committedTranscript} ${phrase}`.trim();
      } else {
        interimTranscript = `${interimTranscript} ${phrase}`.trim();
      }
    }
    transcript.value = `${committedTranscript} ${interimTranscript}`.trim();
    updateReadState();
  });

  startButton.addEventListener("click", () => {
    committedTranscript = transcript.value.trim();
    recognition.start();
  });

  stopButton.addEventListener("click", () => {
    recognition.stop();
  });

  readButton.addEventListener("click", () => {
    if (!("speechSynthesis" in window)) {
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(transcript.value.trim());
    utterance.lang = "nb-NO";
    window.speechSynthesis.speak(utterance);
  });

  updateReadState();
})();
