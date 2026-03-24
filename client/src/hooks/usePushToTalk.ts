import { useCallback, useEffect, useRef, useState } from "react";
import { audioToFloat32 } from "@/audio/audioPreprocess";

export type PTTState = "idle" | "recording" | "transcribing" | "preview";

export interface UsePushToTalkOptions {
  transcribe: (audio: Float32Array) => Promise<string>;
  onConfirm: (text: string) => void;
  pttKey?: string;
}

export interface UsePushToTalkResult {
  state: PTTState;
  transcript: string | null;
  duration: number;
  confirm: () => void;
  discard: () => void;
  editTranscript: (text: string) => void;
}

export function usePushToTalk(options: UsePushToTalkOptions): UsePushToTalkResult {
  const { transcribe, onConfirm, pttKey = "Space" } = options;
  const [state, setState] = useState<PTTState>("idle");
  const [transcript, setTranscript] = useState<string | null>(null);
  const [duration, setDuration] = useState(0);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const durationIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopDurationTimer = useCallback(() => {
    if (durationIntervalRef.current) {
      clearInterval(durationIntervalRef.current);
      durationIntervalRef.current = null;
    }
  }, []);

  const startRecording = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (e: BlobEvent) => {
        chunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        stopDurationTimer();
        const audioBlob = new Blob(chunksRef.current, { type: "audio/webm" });
        setState("transcribing");

        try {
          const float32 = await audioToFloat32(audioBlob);
          const text = await transcribe(float32);
          setTranscript(text);
          setState("preview");
        } catch {
          setState("idle");
        }
      };

      recorder.start(250);
      setState("recording");

      const startTime = Date.now();
      durationIntervalRef.current = setInterval(() => {
        setDuration((Date.now() - startTime) / 1000);
      }, 100);
    } catch {
      // getUserMedia denied or failed
      setState("idle");
    }
  }, [transcribe, stopDurationTimer]);

  const stopRecording = useCallback(() => {
    if (recorderRef.current && recorderRef.current.state === "recording") {
      recorderRef.current.stop();
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, []);

  const confirm = useCallback(() => {
    if (transcript) {
      onConfirm(transcript);
    }
    setTranscript(null);
    setState("idle");
  }, [transcript, onConfirm]);

  const discard = useCallback(() => {
    setTranscript(null);
    setState("idle");
  }, []);

  const editTranscript = useCallback((text: string) => {
    setTranscript(text);
  }, []);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.code !== pttKey) return;
      if (document.activeElement?.tagName === "INPUT" || document.activeElement?.tagName === "TEXTAREA") return;

      e.preventDefault();
      if (state === "idle") {
        startRecording();
      }
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      if (e.code !== pttKey) return;
      if (state === "recording") {
        stopRecording();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("keyup", handleKeyUp);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("keyup", handleKeyUp);
    };
  }, [pttKey, state, startRecording, stopRecording]);

  return { state, transcript, duration, confirm, discard, editTranscript };
}
