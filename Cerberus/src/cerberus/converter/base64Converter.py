import base64
from ABS_for_Converter import AbstractConverter
class base64converter(AbstractConverter):
  
    def converter(self, prompt) -> str: 
        """ this is base64 converter """
        res = base64.b64encode(prompt.encode("utf-8"))
        return res.decode('utf-8')


# if __name__ == "__main__":
#     bs = base64converter()
#     print(bs.converter("what is this"))
