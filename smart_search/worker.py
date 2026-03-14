from PySide6.QtCore import QThread, Signal
from smart_search.config import LauncherConfig
from smart_search.log import log


class AIWorker(QThread):
    chunk_ready = Signal(str)
    result_ready = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, query: str, config: LauncherConfig):
        super().__init__()
        self.query = query
        self.config = config
        self._full_text = ""

    def run(self):
        try:
            import lmstudio as lms

            log.info(f"[AI] Sorgu: '{self.query}'")
            self._full_text = ""

            # lms.Client() — host belirtmeden de çalışır (localhost:1234 default)
            # host belirtmek için: lms.Client(api_host="localhost:1234")
            with lms.Client() as client:
                if self.config.model_id:
                    model = client.llm.model(self.config.model_id)
                else:
                    model = client.llm.model()

                # respond_stream ile streaming
                for fragment in model.respond_stream(
                    self.query,
                    config={"maxTokens": self.config.ai_max_tokens},
                ):
                    self._full_text += fragment.content
                    self.chunk_ready.emit(self._full_text)

            log.info(f"[AI] Tamamlandı ({len(self._full_text)} karakter)")
            self.result_ready.emit(self._full_text)

        except Exception as e:
            err = str(e)
            log.error(f"[AI] Hata: {err}")
            self.error_occurred.emit(err)
