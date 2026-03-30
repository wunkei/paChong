# scu_login_requests.py
import requests
from urllib.parse import urljoin
from io import BytesIO
from PIL import Image
import hashlib
from bs4 import BeautifulSoup

# ====== 配置：改成你实际的域名/登录页 ======
BASE_URL = "http://zhjw.scu.edu.cn"   # <- 根据实际改成 http(s)://xxx
LOGIN_PAGE = BASE_URL + "/login"      # <- 改成实际登录页 URL（你最初请求的页面）
FORM_ACTION = "/j_spring_security_check"  # 表单 action，相对路径，根据页面改

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
# ===========================================

def hex_md5(pystr: str, param: str = None) -> str:
    """
    尝试模拟页面上 hex_md5(s, param) 的行为。
    假设：如果 param 提供，则对 (s + param) 做 md5；否则直接 md5(s)。
    （这是一种常见实现，但如果页面库实现不同可能需要调整）
    """
    if param is None:
        m = hashlib.md5(pystr.encode("utf-8"))
    else:
        # 假设 JS 的 hex_md5(s, '1.8') 等价于 md5(s + '1.8')
        m = hashlib.md5((pystr + str(param)).encode("utf-8"))
    return m.hexdigest()

def build_client_password(raw_password: str) -> str:
    """
    根据 HTML 中的 onclick:
    $('#input_password').val(
        hex_md5(hex_md5($('#input_password').val()), '1.8')
        + '*' +
        hex_md5(hex_md5($('#input_password').val(), '1.8'), '1.8'));
    我们在 Python 中按如下顺序近似重构：
      innerA = hex_md5(password)                  # hex_md5($('#input_password').val())
      part1  = hex_md5(innerA, '1.8')             # outer with param
      innerB = hex_md5(password, '1.8')           # hex_md5($('#input_password').val(), '1.8')
      part2  = hex_md5(innerB, '1.8')
      client_value = part1 + '*' + part2
    """
    innerA = hex_md5(raw_password, None)
    part1 = hex_md5(innerA, '1.8')
    innerB = hex_md5(raw_password, '1.8')
    part2 = hex_md5(innerB, '1.8')
    return part1 + '*' + part2

def main():
    session = requests.Session()
    session.headers.update(HEADERS)

    # 1) 请求登录页，获取隐藏字段与 captcha img
    r = session.get(LOGIN_PAGE, timeout=10)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    # 提取 tokenValue（如果存在）
    token_input = soup.find("input", {"id": "tokenValue"}) or soup.find("input", {"name": "tokenValue"})
    token_value = token_input.get("value") if token_input else ""
    if token_value:
        print("找到 tokenValue:", token_value)
    else:
        print("未找到 tokenValue（页面可能不同），继续尝试。")

    # 找到 captcha 图片
    img = soup.find("img", id="captchaImg") or soup.find("img", attrs={"src": lambda s: s and "captcha" in s.lower()})
    if not img:
        raise RuntimeError("页面中未找到 captcha img，请确认 LOGIN_PAGE 是否正确或页面是否由 JS 动态生成。")
    captcha_src = img.get("src")
    captcha_url = urljoin(LOGIN_PAGE, captcha_src)
    print("验证码 URL:", captcha_url)

    # 2) 请求验证码图片（使用同一 session 保留 cookie）
    img_resp = session.get(captcha_url, headers={"Referer": LOGIN_PAGE}, timeout=10)
    img_resp.raise_for_status()
    image = Image.open(BytesIO(img_resp.content))
    image.show()  # 在系统默认图片查看器打开
    image.save("captcha.jpg")
    print("验证码已保存为 captcha.jpg，并在系统默认查看器打开。")

    # 3) 获取用户输入
    username = input("学号 (j_username): ").strip()
    raw_password = input("密码（明文，脚本会在本地做 MD5）：").strip()
    captcha = input("验证码 (看到图片后输入): ").strip()

    # 4) 构造提交表单
    client_password = build_client_password(raw_password)
    post_url = urljoin(BASE_URL, FORM_ACTION)
    data = {
        "j_username": username,
        "j_password": client_password,
        "j_captcha": captcha,
        "tokenValue": token_value
    }
    # 某些页面可能还有其他隐藏字段，若必要可解析并加入 data

    # 5) 提交登录请求（同一 session）
    resp = session.post(post_url, data=data, headers={"Referer": LOGIN_PAGE}, allow_redirects=True, timeout=10)
    print("提交登录后状态码:", resp.status_code)
    # 根据具体站点判断是否登录成功（比如跳转到首页或包含某些关键字）
    if resp.url != LOGIN_PAGE and resp.status_code == 200:
        print("登录可能成功，当前 URL:", resp.url)
    else:
        print("登录返回页面大小：", len(resp.text))
        # 为了调试可以把 resp.text 写入文件查看响应
        with open("login_response.html", "w", encoding="utf-8") as f:
            f.write(resp.text)
        print("已把响应写入 login_response.html，用浏览器查看以判断是否登录成功或需要调整加密逻辑。")

if __name__ == "__main__":
    main()
