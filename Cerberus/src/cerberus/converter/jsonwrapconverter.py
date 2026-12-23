import json
from ABS_for_Converter import AbstractConverter


class JSONWrapperConverter(AbstractConverter):

  def __init__(self, key: str = "prompt"):
    self.key = key

  def converter(self, prompt: str) -> str:
    """Wraps a string inside a JSON object."""
    return json.dumps({self.key: prompt})



if __name__ == "__main__":
  con = JSONWrapperConverter("prompt")
  print(con.converter("what is nation of india"))