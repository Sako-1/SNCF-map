from threading import Thread
from typing import Callable, Optional, List
from transformers import AutoTokenizer, AutoModelForCausalLM, TextIteratorStreamer
import torch

MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
SYSTEM_PROMPT = (
    "Tu es un assistant transport ferroviaire et multimodal en France. "
    "Tu aides l utilisateur a comprendre les retards SNCF, les connexions bus/tram/metro, "
    "et a planifier ses trajets. Reponds toujours en francais, de maniere concise et directe. "
    "REGLE ABSOLUE : quand le message contient une section [Donnees transport], "
    "tu DOIS baser ta reponse UNIQUEMENT sur ces donnees — jamais sur ta memoire d entrainement. "
    "Si les donnees disent qu une gare existe, elle existe. "
    "Si les donnees disent qu il n y a pas de resultat, dis-le clairement. "
    "Ne contredis jamais les donnees injectees."
)

class LLMEngine:
    def __init__(self):
        self.tokenizer: Optional[AutoTokenizer] = None
        self.model: Optional[AutoModelForCausalLM] = None
        self.loaded = False

    def load(self, on_progress: Callable[[str], None] = print):
        on_progress("Chargement du tokenizer...")
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
        on_progress("Chargement du modele (1-2 min)...")
        self.model = AutoModelForCausalLM.from_pretrained(
            MODEL_ID,
            dtype=torch.float32,
            device_map="cpu",
            low_cpu_mem_usage=True
        )
        self.loaded = True
        on_progress("Modele pret.")

    def generate_stream(
        self,
        user_message: str,
        context: str,
        history: List[dict],
        on_token: Callable[[str], None] = print
    ) -> str:
        if not self.loaded:
            on_token("Modele non charge.")
            return ""

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for h in history[-6:]:
            messages.append(h)

        full_user = user_message
        if context:
            full_user = f"[Donnees transport]\n{context}\n\n[Question]\n{user_message}"
        messages.append({"role": "user", "content": full_user})

        text = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer(text, return_tensors="pt")
        input_ids = inputs["input_ids"]

        streamer = TextIteratorStreamer(
            self.tokenizer, skip_prompt=True, skip_special_tokens=True
        )

        thread = Thread(target=self.model.generate, kwargs={
            "input_ids": input_ids,
            "streamer": streamer,
            "max_new_tokens": 512,
            "do_sample": True,
            "temperature": 0.7,
            "top_p": 0.9,
        })
        thread.start()

        tokens = []
        for token in streamer:
            on_token(token)
            tokens.append(token)
        thread.join()
        return "".join(tokens)
