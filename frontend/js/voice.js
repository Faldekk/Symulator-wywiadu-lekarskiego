const mic = document.querySelector("#mic");
const autoVoice = document.querySelector("#auto-voice");
const player = document.querySelector("#voice-player");

let recorder;
let audioUrl;
let playback = 0;
let speechRequest;

function stopVoice() {
  playback += 1;
  speechRequest?.abort();
  speechRequest = undefined;
  player.pause();
  player.hidden = true;
  player.removeAttribute("src");
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  audioUrl = undefined;
}

async function playPatient(text) {
  if (!visitReady || visitEnded) return;
  stopVoice();
  const request = playback;
  const controller = new AbortController();
  speechRequest = controller;
  try {
    const response = await fetch("/api/voice/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
      signal: controller.signal,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(
        typeof error.detail === "string"
          ? error.detail
          : "Głos pacjenta jest chwilowo niedostępny.",
      );
    }
    const audio = await response.blob();
    if (request !== playback || visitEnded) return;
    audioUrl = URL.createObjectURL(audio);
    player.src = audioUrl;
    player.hidden = false;
    await player.play();
  } catch (error) {
    if (request === playback && !visitEnded && error.name !== "AbortError")
      statusMessage.textContent = player.hidden
        ? error.message ||
          "Nie udało się pobrać głosu pacjenta. Kliknij „Odsłuchaj”, aby spróbować ponownie."
        : "Przeglądarka nie rozpoczęła odtwarzania. Użyj odtwarzacza głosu.";
  } finally {
    if (speechRequest === controller) speechRequest = undefined;
  }
}

autoVoice.addEventListener("change", () => {
  if (!autoVoice.checked) stopVoice();
});

function finishRecording() {
  if (recorder?.state === "recording") recorder.stop();
}

mic.addEventListener("click", async () => {
  if (!visitReady || visitEnded) return;
  if (recorder?.state === "recording") {
    finishRecording();
    return;
  }
  if (
    button.disabled ||
    !navigator.mediaDevices?.getUserMedia ||
    !window.MediaRecorder
  ) {
    if (!button.disabled)
      statusMessage.textContent =
        "Mikrofon jest niedostępny w tej przeglądarce.";
    return;
  }

  mic.disabled = true;
  button.disabled = true;
  let stream;
  try {
    stopVoice();
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (form.hidden || visitEnded) return;
    const activeRecorder = new MediaRecorder(stream);
    recorder = activeRecorder;
    const chunks = [];
    recorder.addEventListener("dataavailable", (event) =>
      chunks.push(event.data),
    );
    recorder.addEventListener("stop", async () => {
      clearTimeout(limit);
      stream.getTracks().forEach((track) => track.stop());
      mic.textContent = "Nagraj pytanie";
      mic.disabled = true;
      if (visitReady && !visitEnded)
        statusMessage.textContent = "Rozpoznawanie mowy…";
      try {
        if (form.hidden || visitEnded) return;
        const audio = new Blob(chunks, { type: activeRecorder.mimeType });
        const response = await fetch("/api/voice/transcribe", {
          method: "POST",
          body: audio,
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Błąd transkrypcji.");
        if (visitEnded) return;
        input.value = [input.value.trim(), data.text]
          .filter(Boolean)
          .join(" ")
          .slice(0, input.maxLength);
        statusMessage.textContent = "Sprawdź tekst i kliknij „Wyślij”.";
        if (
          input.getClientRects().length &&
          !document.activeElement?.matches("input, textarea, select")
        )
          input.focus();
      } catch (error) {
        if (!visitEnded) statusMessage.textContent = error.message;
      } finally {
        if (recorder === activeRecorder) recorder = undefined;
        mic.disabled = !visitReady || visitEnded;
        button.disabled = !visitReady || visitEnded;
      }
    });
    recorder.start();
    const limit = setTimeout(finishRecording, 30_000);
    mic.textContent = "Zakończ nagranie";
    mic.disabled = false;
    statusMessage.textContent = "Nagrywanie…";
  } catch {
    statusMessage.textContent =
      "Nie udało się uruchomić mikrofonu. Sprawdź uprawnienia przeglądarki.";
  } finally {
    if (recorder?.state !== "recording") {
      stream?.getTracks().forEach((track) => track.stop());
      recorder = undefined;
      mic.disabled = !visitReady || visitEnded;
      button.disabled = !visitReady || visitEnded;
    }
  }
});
