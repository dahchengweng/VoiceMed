from opencc import OpenCC

class OpenccService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(OpenccService, cls).__new__(cls)
            # 初始化 opencc：s2twp 代表 簡體 -> 臺灣正體 (含常用詞彙修正)
            cls._instance.converter = OpenCC('s2twp')
        return cls._instance

    def to_taiwan_traditional(self, text: str) -> str:
        """ 將輸入的字串進行全自動的台灣繁體術語轉換 """
        if not text:
            return ""
        return self.converter.convert(text)
