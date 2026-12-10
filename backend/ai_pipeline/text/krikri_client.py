"""
ai_pipeline/text/krikri_client.py — σύνδεση με το Krikri μέσω OpenAI-compatible API.

Το ίδιο API (POST {base_url}/chat/completions) το προσφέρουν:
    llama.cpp   llama-server -hf ilsp/Llama-Krikri-8B-Instruct-GGUF:Q4_K_M --port 8080   -> http://localhost:8080/v1
    Ollama      ollama run hf.co/ilsp/Llama-Krikri-8B-Instruct-GGUF:Q4_K_M               -> http://localhost:11434/v1
    vLLM        vllm serve ilsp/Llama-Krikri-8B-Instruct                                 -> http://localhost:8000/v1
Έτσι ο κώδικας δεν αλλάζει όταν περάσουμε από το laptop (Ollama) στον server του ΑΠΘ (llama.cpp ή vLLM).
Η Δομή_project αφήνει ανοιχτό αν θα σερβίρεται με Ollama ή llama.cpp· με αυτό το API δεν χρειάζεται απόφαση τώρα.

Μόνο stdlib (urllib): καμία νέα εξάρτηση.
ΣΗΜΑΝΤΙΚΟ: ο server του μοντέλου πρέπει να είναι τοπικός ή στο δίκτυο του ΑΠΘ. Κανένα δεδομένο σε τρίτους.
"""
import json
import queue
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional, Protocol, Union

KRIKRI_GGUF = "ilsp/Llama-Krikri-8B-Instruct-GGUF:Q4_K_M"
CANCEL_GRACE_S = 0.2     # ΠΡΟΣΧΕΔΙΟ: μετά τη λήξη του ορίου, έως τόση αναμονή για να κλείσει το thread της κλήσης


class LLMError(RuntimeError):
    """Οποιαδήποτε αποτυχία κλήσης (δίκτυο, timeout, HTTP, μη έγκυρη, κομμένη ή κενή απάντηση, άλλη ενεργή κλήση).
    Ο presenter κάνει fallback."""


class LLMBusy(LLMError):
    """Υπάρχει ήδη ενεργή κλήση: το LLM ΔΕΝ κλήθηκε."""


class LLMTimeout(LLMError):
    """Έληξε το συνολικό όριο της κλήσης (ή το όριο μιας λειτουργίας socket)."""


class _Call:
    """Το socket ΜΙΑΣ κλήσης, ώστε να κλείνει όταν λήξει το συνολικό όριο. Μετά το cancel() δεν στέλνεται αίτημα σε
    σύνδεση που άνοιξε αργά (π.χ. αργό DNS)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._sock: Optional[socket.socket] = None
        self._cancelled = False

    def attach(self, sock: socket.socket) -> None:
        with self._lock:
            self._sock = sock
            if self._cancelled:
                raise TimeoutError("call cancelled")

    def cancel(self) -> None:
        with self._lock:
            self._cancelled = True
            if self._sock is not None:
                try:
                    socket.socket.shutdown(self._sock, socket.SHUT_RDWR)   # ξυπνά το recv· το close() δεν αρκεί
                except OSError:
                    pass                                                   # έχει ήδη κλείσει

    def handlers(self) -> list[urllib.request.BaseHandler]:
        """Οι handlers του urllib (http και https)· η μόνη διαφορά είναι ότι δηλώνουν εδώ το socket τους."""
        call = self

        def tracked(http_class):
            class Connection(http_class):
                def connect(self):
                    super().connect()
                    call.attach(self.sock)
            return Connection

        class Http(urllib.request.HTTPHandler):
            def do_open(self, http_class, req, **kwargs):
                return super().do_open(tracked(http_class), req, **kwargs)

        class Https(urllib.request.HTTPSHandler):
            def do_open(self, http_class, req, **kwargs):
                return super().do_open(tracked(http_class), req, **kwargs)

        return [Http(), Https()]


@dataclass(frozen=True)
class GenerationResult:
    text: str
    model: str
    latency_s: float
    finish_reason: Optional[str] = None


class ChatClient(Protocol):
    model_id: str

    def generate(self, messages: list[dict], temperature: float, max_tokens: int,
                 seed: Optional[int] = None, response_format: Optional[dict] = None) -> GenerationResult: ...


class OpenAICompatibleClient:
    def __init__(self, base_url: str, model: str, api_key: Optional[str] = None, timeout_s: float = 20.0):
        """timeout_s: ΣΥΝΟΛΙΚΟ όριο ανά κλήση (DNS, σύνδεση, αναμονή και ανάγνωση της απάντησης).
        generate(): έως ΜΙΑ ενεργή κλήση ανά client (ΠΡΟΣΧΕΔΙΟ). Η εφαρμογή έχει έναν client ανά διεργασία."""
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.model_id = model
        self.api_key = api_key
        self.timeout_s = timeout_s
        host = urllib.parse.urlparse(self.base_url).hostname or ""
        # τοπικός server: ποτέ μέσω proxy του συστήματος (αλλιώς τα αιτήματα θα έφευγαν προς τα έξω)
        self._no_proxy = host in {"localhost", "127.0.0.1", "::1"}
        self._slot = threading.Lock()

    def _exchange(self, call: _Call, method: str, path: str, payload: Optional[dict]) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        proxy = [urllib.request.ProxyHandler({})] if self._no_proxy else []
        opener = urllib.request.build_opener(*proxy, *call.handlers())
        with opener.open(req, timeout=self.timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _request(self, method: str, path: str, payload: Optional[dict] = None,
                 on_exit: Callable[[], None] = lambda: None) -> dict:
        """Μία κλήση με συνολικό όριο timeout_s. Το timeout του urllib ισχύει ανά λειτουργία socket: ένας server που
        στέλνει λίγα bytes κάθε τόσο το ανανεώνει συνεχώς. Γι' αυτό η κλήση τρέχει σε δικό της daemon thread και, μόλις
        λήξει το όριο, το socket κλείνει και το thread τελειώνει. Αν δεν έχει ανοίξει ακόμη σύνδεση (DNS, connect, TLS),
        το thread τελειώνει όταν τελειώσει αυτό το βήμα, χωρίς να στείλει το αίτημα. Κάθε εξαίρεση γίνεται LLMError.
        on_exit: καλείται μία φορά, όταν τελειώσει το THREAD (όχι όταν λήξει το όριο), πριν επιστρέψει το αποτέλεσμα."""
        call = _Call()
        outcome: queue.SimpleQueue = queue.SimpleQueue()

        def work() -> None:
            try:
                result = (self._exchange(call, method, path, payload), None)
            except Exception as e:
                result = (None, e)
            finally:
                on_exit()
            outcome.put(result)

        worker = threading.Thread(target=work, name="llm-call", daemon=True)
        try:
            try:
                worker.start()
            except Exception:                        # δεν ξεκίνησε thread (π.χ. όριο του συστήματος)
                on_exit()
                raise
            body, error = outcome.get(timeout=self.timeout_s)
            if error is not None:
                raise error
            return body
        except queue.Empty as e:
            call.cancel()
            worker.join(CANCEL_GRACE_S)              # συνήθως αμέσως· ώστε το επόμενο μήνυμα να μη βρει «ενεργή κλήση»
            raise LLMTimeout(f"total timeout of {self.timeout_s:g} s exceeded") from e
        except urllib.error.HTTPError as e:
            raise LLMError(f"HTTP {e.code} from {self.base_url}{path}") from e
        except OSError as e:                         # και URLError, TimeoutError, RemoteDisconnected
            timed_out = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError)
            raise (LLMTimeout if timed_out else LLMError)(f"cannot reach {self.base_url}{path}: {e}") from e
        except json.JSONDecodeError as e:
            raise LLMError("response is not JSON") from e
        except Exception as e:                       # HTTPException, ValueError (και UnicodeDecodeError) κ.λπ.
            # Μόνο ο τύπος: το μήνυμα (π.χ. BadStatusLine) μπορεί να έχει κείμενο της απάντησης και θα πήγαινε στο audit.
            raise LLMError(f"call failed: {type(e).__name__}") from e
        finally:
            call.cancel()

    def generate(self, messages: list[dict], temperature: float, max_tokens: int,
                 seed: Optional[int] = None, response_format: Optional[dict] = None) -> GenerationResult:
        """response_format: προαιρετικό (OpenAI-compatible), π.χ. JSON schema για τον Βοηθό (rag_qa).
        ValueError αν λείπει μήνυμα system ή κάποιο είναι κενό (λάθος του κώδικα, πριν από κάθε κλήση δικτύου· αλλιώς
        ο server θα έβαζε δικό του system)· LLMError για κάθε αποτυχία της κλήσης, αν finish_reason != "stop" (π.χ.
        "length": κομμένο κείμενο) και, αμέσως και χωρίς αναμονή, αν υπάρχει ήδη ενεργή κλήση (LLMBusy)."""
        systems = [m.get("content") for m in messages if m.get("role") == "system"]
        if not systems or not all(isinstance(s, str) and s.strip() for s in systems):
            raise ValueError("missing or empty system message")
        payload = {"model": self.model, "messages": messages, "temperature": temperature,
                   "max_tokens": max_tokens, "stream": False}
        if seed is not None:
            payload["seed"] = seed
        if response_format is not None:
            payload["response_format"] = response_format
        if not self._slot.acquire(blocking=False):
            raise LLMBusy("busy: another call is active")
        t0 = time.monotonic()
        body = self._request("POST", "/chat/completions", payload, on_exit=self._slot.release)
        latency = time.monotonic() - t0
        try:
            choice = body["choices"][0]
            text = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
            model = body.get("model", self.model)
        except (KeyError, IndexError, TypeError, AttributeError) as e:
            raise LLMError("unexpected response shape") from e
        if finish_reason != "stop":                  # και όταν λείπει
            raise LLMError(f"finish_reason is not 'stop': {str(finish_reason)[:20]!r}")
        if not isinstance(text, str) or not text.strip():
            raise LLMError("empty completion")
        return GenerationResult(text, model, latency, finish_reason)

    def available_models(self) -> list[str]:
        """GET /models: για έλεγχο ότι ο server τρέχει και ότι το μοντέλο υπάρχει."""
        body = self._request("GET", "/models")
        try:
            return [m.get("id", "") for m in body.get("data", [])]
        except (TypeError, AttributeError) as e:
            raise LLMError("unexpected response shape") from e


class ScriptedClient:
    """ΜΟΝΟ για tests και demo χωρίς μοντέλο: επιστρέφει προκαθορισμένες απαντήσεις με τη σειρά, ή καλεί
    συνάρτηση (messages -> κείμενο). Ένα στοιχείο Exception προκαλεί LLMError (π.χ. για να φανεί το fallback)."""

    def __init__(self, replies: Union[list, Callable[[list[dict]], str]], model_id: str = "scripted-demo"):
        self.replies = replies
        self.model_id = model_id
        self.calls: list[list[dict]] = []

    def generate(self, messages, temperature, max_tokens, seed=None, response_format=None) -> GenerationResult:
        self.calls.append(messages)
        if callable(self.replies):
            reply = self.replies(messages)
        else:
            if not self.replies:
                raise LLMError("no scripted reply left")
            reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise LLMError(str(reply)) from reply
        return GenerationResult(reply, self.model_id, 0.0, "stop")
