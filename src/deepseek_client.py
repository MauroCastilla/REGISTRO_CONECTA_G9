# src/deepseek_client.py
import logging
import threading
import time as _time
import requests
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional
from config import Config

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  Circuit Breaker — ISO 25010: Reliability / Fault Tolerance
# ══════════════════════════════════════════════════════════════════════════════

class CircuitState(Enum):
    CLOSED    = "CLOSED"     # Normal: todas las llamadas pasan
    OPEN      = "OPEN"       # Fallo detectado: llamadas rechazadas con fallback
    HALF_OPEN = "HALF_OPEN"  # Prueba: una llamada para verificar recuperación


class CircuitBreaker:
    """
    Protege al sistema de fallos en cascada cuando DeepSeek API no responde.

    Transiciones:
      CLOSED   → 3 fallos consecutivos             → OPEN
      OPEN     → 60 s transcurridos                → HALF_OPEN
      HALF_OPEN → llamada de prueba exitosa         → CLOSED
      HALF_OPEN → llamada de prueba fallida         → OPEN  (reinicia timer)
    """

    def __init__(self, failure_threshold: int = 3, recovery_timeout: int = 60):
        self.failure_threshold  = failure_threshold
        self.recovery_timeout   = recovery_timeout

        self._state                  = CircuitState.CLOSED
        self._consecutive_failures   = 0
        self._opened_at: Optional[float] = None
        self._last_state_change      = datetime.now().isoformat()

        # Contadores acumulados (no se resetean al cerrar el circuito)
        self._total_calls     = 0
        self._total_successes = 0
        self._total_failures  = 0
        self._rejected_calls  = 0

        self._lock = threading.Lock()

    # ── API pública ───────────────────────────────────────────────────────────

    @property
    def state(self) -> CircuitState:
        return self._state

    def allow_request(self) -> bool:
        """Devuelve True si la llamada puede pasar según el estado del circuito."""
        with self._lock:
            if self._state == CircuitState.CLOSED:
                return True

            if self._state == CircuitState.OPEN:
                elapsed = _time.monotonic() - self._opened_at
                if elapsed >= self.recovery_timeout:
                    self._transition(CircuitState.HALF_OPEN)
                    return True          # primera llamada de prueba
                self._rejected_calls += 1
                return False

            # HALF_OPEN: la transición ya abrió el paso para la prueba
            return True

    def record_success(self):
        """Registra una llamada exitosa y cierra el circuito si estaba en prueba."""
        with self._lock:
            self._total_calls    += 1
            self._total_successes += 1

            prev = self._state
            self._consecutive_failures = 0
            self._transition(CircuitState.CLOSED)

            if prev == CircuitState.HALF_OPEN:
                logger.info(
                    "event=circuit_breaker_closed reason=probe_success"
                )

    def record_failure(self):
        """Registra un fallo y abre el circuito si se alcanza el umbral."""
        with self._lock:
            self._total_calls    += 1
            self._total_failures += 1
            self._consecutive_failures += 1

            if self._state == CircuitState.HALF_OPEN:
                logger.warning(
                    "event=circuit_breaker_opened reason=probe_failed "
                    "consecutive_failures=%d", self._consecutive_failures
                )
                self._transition(CircuitState.OPEN)

            elif self._state == CircuitState.CLOSED:
                if self._consecutive_failures >= self.failure_threshold:
                    logger.warning(
                        "event=circuit_breaker_opened reason=threshold_reached "
                        "threshold=%d consecutive_failures=%d",
                        self.failure_threshold, self._consecutive_failures
                    )
                    self._transition(CircuitState.OPEN)

    def get_status(self) -> Dict:
        """Retorna el estado completo para ser expuesto en GET /health."""
        with self._lock:
            secs_open         = None
            secs_until_probe  = None

            if self._state == CircuitState.OPEN and self._opened_at:
                secs_open        = round(_time.monotonic() - self._opened_at, 1)
                secs_until_probe = round(max(0.0, self.recovery_timeout - secs_open), 1)

            failure_rate = (
                round(self._total_failures / self._total_calls * 100, 1)
                if self._total_calls > 0 else 0.0
            )

            return {
                'iso25010_tactic': 'Reliability — Fault Tolerance (circuit breaker)',
                'state': self._state.value,
                'consecutive_failures': self._consecutive_failures,
                'failure_threshold': self.failure_threshold,
                'recovery_timeout_s': self.recovery_timeout,
                'seconds_open': secs_open,
                'seconds_until_probe': secs_until_probe,
                'last_state_change': self._last_state_change,
                'total_calls': self._total_calls,
                'total_successes': self._total_successes,
                'total_failures': self._total_failures,
                'rejected_calls': self._rejected_calls,
                'failure_rate_pct': failure_rate,
            }

    # ── privado ───────────────────────────────────────────────────────────────

    def _transition(self, new_state: CircuitState):
        if new_state != self._state:
            logger.info(
                "event=circuit_state_change from=%s to=%s",
                self._state.value, new_state.value
            )
            self._state             = new_state
            self._last_state_change = datetime.now().isoformat()
            if new_state == CircuitState.OPEN:
                self._opened_at = _time.monotonic()


# ══════════════════════════════════════════════════════════════════════════════
#  DeepSeek client
# ══════════════════════════════════════════════════════════════════════════════

class DeepSeekClient:
    def __init__(self):
        self.api_key  = Config.DEEPSEEK_API_KEY
        self.api_url  = Config.DEEPSEEK_API_URL
        self.model    = Config.LLM_MODEL
        self.headers  = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}'
        }
        self.circuit_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=60)
        logger.info("✅ DeepSeekClient inicializado - Modelo: %s", self.model)

    def generate_response(self, context: str, question: str) -> str:
        """Genera respuesta con contexto RAG, protegida por circuit breaker."""

        # ── Circuit breaker check ─────────────────────────────────────────────
        if not self.circuit_breaker.allow_request():
            cb = self.circuit_breaker.get_status()
            logger.warning(
                "event=circuit_breaker_rejected state=%s seconds_until_probe=%.1f",
                cb['state'], cb.get('seconds_until_probe') or 0
            )
            return self._fallback_circuit_open(question)

        system_prompt = """Eres un asistente especializado en normativa SUNARP.

INSTRUCCIONES CRÍTICAS:
1. Responde ÚNICAMENTE con base en la información proporcionada en los documentos
2. SIEMPRE cita textualmente los fragmentos relevantes de los documentos
3. Sé específico y directo - no agregues información que no esté en los documentos
4. Si encuentras el texto exacto que responde la pregunta, ÚSALO directamente
5. Estructura tu respuesta: primero la respuesta directa, luego la cita, luego la explicación

FORMATO PREFERIDO:
[Respuesta directa]
"[Cita textual del documento]"
[Explicación breve de lo que significa]"""

        user_prompt = (
            f"CONTEXTO PROVISTO:\n{context}\n\n"
            f"RESPONDE esta pregunta: {question}\n\n"
            "Recuerda: Usa citas textuales y sé específico. No inventes información."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 800,
            "stream": False,
        }

        try:
            logger.info("🌐 Enviando solicitud a DeepSeek API...")
            response = requests.post(
                self.api_url, headers=self.headers, json=payload, timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                answer = result['choices'][0]['message']['content'].strip()
                logger.info("✅ Respuesta recibida: %d caracteres", len(answer))

                if not self._validate_answer_quality(answer, context):
                    logger.warning("🔄 Respuesta muy genérica, usando fallback de contexto")
                    # Fallo lógico: no penaliza el circuit breaker (la API respondió bien)
                    return self._create_context_fallback(context, question)

                self.circuit_breaker.record_success()
                return answer

            else:
                logger.error("❌ Error API DeepSeek: %d - %s",
                             response.status_code, response.text[:200])
                self.circuit_breaker.record_failure()
                return self._create_context_fallback(context, question)

        except requests.exceptions.Timeout:
            logger.error("⏰ Timeout en llamada a DeepSeek API")
            self.circuit_breaker.record_failure()
            return self._create_context_fallback(context, question)

        except requests.exceptions.ConnectionError:
            logger.error("🔌 Error de conexión con DeepSeek API")
            self.circuit_breaker.record_failure()
            return self._create_context_fallback(context, question)

        except Exception as e:
            logger.error("❌ Error inesperado con DeepSeek: %s", e)
            self.circuit_breaker.record_failure()
            return self._create_context_fallback(context, question)

    # ── validación y fallbacks ────────────────────────────────────────────────

    def _validate_answer_quality(self, answer: str, context: str) -> bool:
        if len(answer) < 50:
            return False
        has_quotes = any(c in answer for c in ('"', '“', '”'))
        has_specific = any(t in answer.lower() for t in [
            'según', 'establece', 'dispone', 'artículo', 'ley',
            'resolución', 'según el documento', 'conforme a',
        ])
        is_generic = any(p in answer.lower() for p in [
            'no tengo información', 'no puedo responder',
            'basándome en la documentación', 'de acuerdo con',
        ])
        return (has_quotes or has_specific) and not is_generic

    def _fallback_circuit_open(self, question: str) -> str:
        """Respuesta cuando el circuito está OPEN (DeepSeek no disponible)."""
        cb = self.circuit_breaker.get_status()
        wait = cb.get('seconds_until_probe')
        wait_msg = f" El servicio se intentará restablecer en ~{int(wait)} segundos." if wait else ""
        return (
            f"El servicio de generación de respuestas está temporalmente no disponible "
            f"debido a fallos reiterados en la conexión con DeepSeek API.{wait_msg} "
            "Por favor, intenta nuevamente en unos momentos."
        )

    def _create_context_fallback(self, context: str, question: str) -> str:
        """Fallback basado en el contexto cuando la API falla pero el circuito aún permite llamadas."""
        try:
            lines = context.split('\n')
            question_terms = self._extract_key_terms(question)
            legal_terms = [
                'nulidad', 'mandato', 'judicial', 'inscripción', 'resolución',
                'artículo', 'ley', 'convocatoria', 'asamblea', 'acuerdo',
            ]
            relevant = []
            for line in lines:
                ll = line.lower()
                if (sum(1 for t in question_terms if t in ll) >= 1 or
                        sum(1 for t in legal_terms if t in ll) >= 2):
                    relevant.append(line.strip())

            if relevant:
                cleaned = []
                for line in relevant[:3]:
                    line = line.replace('--- DOCUMENTO', 'En el documento')
                    line = line.replace('Fuente:', 'Fuente')
                    line = line.replace('Contenido:', 'establece:')
                    cleaned.append(line)
                return "Basándome en la documentación consultada:\n\n" + "\n".join(cleaned)

            return (
                "De acuerdo con la normativa SUNARP consultada, se aplican las disposiciones "
                "establecidas para este tipo de procedimientos. Sin embargo, no encontré "
                "información textual específica sobre este tema en los documentos actuales."
            )
        except Exception as e:
            logger.error("❌ Error creando fallback de contexto: %s", e)
            return (
                "He consultado la documentación SUNARP disponible, "
                "pero no puedo proporcionar una respuesta específica en este momento."
            )

    def _extract_key_terms(self, text: str) -> list:
        stop_words = {
            'qué', 'cómo', 'cuál', 'cuáles', 'por', 'para', 'sobre', 'con',
            'del', 'de', 'la', 'el', 'y', 'en', 'se', 'una', 'un', 'es', 'son',
            'lo', 'que', 'explica', 'dio', 'mérito',
        }
        words = text.lower().split()
        return list({
            w.strip('.,;!?()[]{}"\'') for w in words
            if w not in stop_words and len(w) > 3
        })

    def health_check(self) -> Dict[str, Any]:
        """Estado del cliente incluyendo el circuit breaker."""
        return {
            'model': self.model,
            'circuit_breaker': self.circuit_breaker.get_status(),
            'api_available': self.circuit_breaker.state == CircuitState.CLOSED,
        }
