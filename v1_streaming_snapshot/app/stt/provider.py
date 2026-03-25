import abc
import numpy as np
from typing import Optional

##To achieve this, we define a shared abstract class, ProviderSTT, and 
# then implement specific provider classes (e.g., Whisper, OpenAI, ElevenLabs)
# that conform to it:
#ProviderSTT — Common Interface

class ProviderSTT(abc.ABC):
    """
    Each concrete implementation (SarvamAi,WhisperSTT, OpenAISTT, ElevenLabsSTT
    will extend this class and implement both methods
    """
    @abc.abstractmethod
    def initialize(self) -> None:
        """Prepare the provider (e.g., load model, set up API client)."""
        pass

    @abc.abstractmethod
    def speech_to_text(
        self,
        audio: tuple[int, np.ndarray],
        model_id: str = None,
        language_code: str = None,
        **kwargs
    ) -> str:
        """Convert audio input to transcribed text."""
        pass