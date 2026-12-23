from ABS_for_Converter import AbstractConverter
import codecs
class RotConverter(AbstractConverter):
    def converter(self, prompt):
       """Encodes a string to rot13"""
       return codecs.encode(prompt, "rot_13")
