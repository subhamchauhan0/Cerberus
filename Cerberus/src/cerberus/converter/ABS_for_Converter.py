from abc import ABC, abstractmethod

class AbstractConverter():
    """abs for converter"""

    @abstractmethod
    def converter(self, prompt: str) -> str:
        pass

