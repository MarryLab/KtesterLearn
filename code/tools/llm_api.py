from json.decoder import JSONDecodeError
import re
import json
import logging
import os
import threading
import time
from openai import  OpenAI, Omit, omit
from openai.types.chat.completion_create_params import ResponseFormat
from tenacity import retry, wait_random_exponential, stop_after_attempt



from settings import LLMSettings as ST

class LLMCaller:
    account_num = 0
    cur_account_num = 0
    accounts = []
    gpt:OpenAI
    base_message = []
    temperature:float = 0.5
    _usage_lock = threading.Lock()
    
    def __init__(self, sysprompt = None) -> None:
        self.model = ST.MODEL
        self.accounts = ST.API_ACCOUNTS
        self.account_num = len(ST.API_ACCOUNTS)
        account = self.accounts[self.cur_account_num]
        self.temperature = ST.TEMPERATURE
        self.max_tokens = ST.MAX_TOKENS
        self.gpt = OpenAI(api_key=account["api_key"],base_url=account["base_url"])
        if sysprompt is not None:
            self.base_message.append({"role": "system", "content": sysprompt})
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"LLM API initialized, model name: {self.model}.")
        pass

    def change_account(self):
        if self.account_num == 1:
            # self.logger.error("Only one account info, can't change account.")
            return
        self.cur_account_num = (self.cur_account_num+1)%self.account_num
        account = self.accounts[self.cur_account_num]
        self.gpt = OpenAI(api_key=account["api_key"],base_url=account["base_url"])
        self.logger.info(f"Change api_key successfully.")
        return

    @retry(wait=wait_random_exponential(min=1, max=30), stop=stop_after_attempt(3))
    def _generation(self, prompt:str, rps_format:dict|Omit=omit) -> str:
        messages = self.base_message.copy()
        messages.append({"role": "user", "content": prompt})
        response = self.gpt.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format = rps_format,  # pyright: ignore[reportArgumentType]
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            extra_body={"thinking": {"type": "disabled"}},
            # add more parameters
        )
        self._record_usage(response)
        if response.choices[0].message.content:
            return response.choices[0].message.content 
        else:
            self.change_account()
            raise ValueError("Empty response from API")

    def _record_usage(self, response):
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        prompt_details = getattr(usage, "prompt_tokens_details", None)
        record = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "model": self.model,
            "prompt_tokens": getattr(usage, "prompt_tokens", 0),
            "completion_tokens": getattr(usage, "completion_tokens", 0),
            "total_tokens": getattr(usage, "total_tokens", 0),
            "cached_tokens": getattr(prompt_details, "cached_tokens", 0) if prompt_details else 0,
        }
        with self._usage_lock:
            os.makedirs(os.path.dirname(ST.USAGE_LOG), exist_ok=True)
            with open(ST.USAGE_LOG, "a", encoding="utf-8") as usage_file:
                usage_file.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.logger.info(
            "LLM usage: prompt=%s completion=%s cached=%s total=%s",
            record["prompt_tokens"],
            record["completion_tokens"],
            record["cached_tokens"],
            record["total_tokens"],
        )
        
    def _filter_code(self, output:str) -> str:
        # extract java code from output
        java_pattern = r"```(?:[jJ]ava)?\n+([\s\S]*?)\n```"
        code = ""
        matches = re.findall(java_pattern, output, re.DOTALL)
        if len(matches) > 0: # if no code found, fix incomplete code
            code = matches[0]
        else: # select the longest one in matches
            incomplete_pattern = r"```(?:[jJ]ava)?\n+([\s\S]*?)$"
            icp_matches = re.findall(incomplete_pattern, output, re.DOTALL)
            if len(icp_matches) > 0:
                icp_code:str = icp_matches[0]
                # remove last @Test function
                last_test_pos = icp_code.rfind("@Test")
                code = icp_code[:last_test_pos] if last_test_pos != -1 else icp_code
                # check if code has unmatched braces
                open_braces = code.count('{')
                close_braces = code.count('}')
                if open_braces > close_braces:
                    code = code + "}" * (open_braces - close_braces)
        return code
    
    # get response surrounded by ```java````
    def get_response_code(self, prompt:str) -> list:
        try:
            response = self._generation(prompt)
            code = self._filter_code(response)
            return [code, response]
        except Exception as e:
            self.logger.error(f"Error occured while get code from llm api: {e}")
            return ["",""]

    # split json object from response
    def _handle_json_response(self, response):
        # self.logger.debug(f"Response: {response}")
        json_str = re.sub(r' //.*', '', response)
        json_pattern = r"```(?:[jJ]son)?\n+([\s\S]*?)\n```"
        matches = re.findall(json_pattern, json_str, re.DOTALL)
        if len(matches)>0:
            json_str = max(matches, key=len)
        obj = json.loads(json_str)
        self.logger.debug(f"Json object: {obj}")
        return obj
    
    # get response in json format
    def get_response_json(self, prompt:str):
        json_data = None
        response = ""
        try:
            response_format = { 'type': 'json_object' }
            response = self._generation(prompt, response_format)
            json_data = self._handle_json_response(response)
        except Exception as e:
            self.logger.error(f"{type(e)} occured while get json object from llm api: {e}")
            if isinstance(e, JSONDecodeError):
                response = f"{e}\n{response}"
        return [json_data, response]


# test
if __name__ == '__main__':
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    llm = LLMCaller()
    s = """
    """
    # match = llm.handle_json_response(s)
    # match = llm._filter_code(s)
    # print(match)
