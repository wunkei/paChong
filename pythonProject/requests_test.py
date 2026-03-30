import requests
content = input('please input erl: ')
url = content
headers = {
    "user-agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
           }
resp = requests.get(url,headers=headers)
resp.encoding='utf-8'
print(resp.text)
print(resp.request.headers)
