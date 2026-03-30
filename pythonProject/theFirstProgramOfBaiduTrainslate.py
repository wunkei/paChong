import requests
url = 'https://fanyi.baidu.com/sug'
data={'kw':input('please input the ward that you want to know:')}
resp = requests.post(url,data=data)
print(resp.json())