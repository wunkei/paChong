import requests
from urllib.parse import urljoin
from io import BytesIO
from PIL import Image
import hashlib
from bs4 import BeautifulSoup
import os

# ====== 配置：請確保這些值與當前網站匹配 ======
# 1. 基礎 URL
BASE_URL = "http://zhjw.scu.edu.cn"
# 2. 初始訪問的登入頁面
LOGIN_PAGE_URL = urljoin(BASE_URL, "/login")
# 3. 登入表單提交的 action URL (在瀏覽器開發者工具 F12 -> Network 中查看)
FORM_ACTION_PATH = "/j_spring_security_check"

# 更新 Headers 以更準確地模擬瀏覽器行為
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Referer": LOGIN_PAGE_URL,
    "Origin": BASE_URL,  # 新增 Origin Header，這通常是必要的
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1"
}


# =================================================

def hex_md5(pystr: str, salt: str = None) -> str:
    """
    模擬頁面上的 hex_md5 加密。
    根據常見實現，帶 salt 的版本通常是將 salt 附加到字串後再加密。
    """
    if salt:
        pystr = pystr + str(salt)

    m = hashlib.md5(pystr.encode("utf-8"))
    return m.hexdigest()


def build_client_password(raw_password: str) -> str:
    """
    根據原始頁面的 JavaScript 邏輯構建加密後的密碼。
    原始邏輯 (可能已改變):
    hex_md5(hex_md5(password), '1.8') + '*' + hex_md5(hex_md5(password, '1.8'), '1.8')

    偵錯提示：
    - 如果登入失敗，最可能出錯的是這裡。
    - 網站可能更改了 salt ('1.8') 或整個加密流程。
    - 請在瀏覽器中查看 http://zhjw.scu.edu.cn/js/login/login.js 檔案，
      尋找 onclick 事件或相關函式，確認加密邏輯是否與此處的實現一致。
    """
    innerA = hex_md5(raw_password)
    part1 = hex_md5(innerA, '1.8')
    innerB = hex_md5(raw_password, '1.8')
    part2 = hex_md5(innerB, '1.8')
    return f"{part1}*{part2}"


def main():
    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        # 1. 請求登入頁，獲取 Cookie 和隱藏欄位
        print(f"正在訪問登入頁面: {LOGIN_PAGE_URL}")
        r = session.get(LOGIN_PAGE_URL, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        # 2. 提取隱藏的 token (如果存在)
        token_input = soup.find("input", {"id": "tokenValue"}) or soup.find("input", {"name": "tokenValue"})
        token_value = token_input.get("value") if token_input else ""
        if token_value:
            print(f"找到 tokenValue: {token_value}")
        else:
            print("警告: 未在頁面中找到 tokenValue。如果登入失敗，這可能是一個原因。")

        # 3. 找到並下載驗證碼
        img_tag = soup.find("img", id="captchaImg")
        if not img_tag:
            # 如果 ID 找不到，嘗試通過 src 關鍵字模糊查找
            img_tag = soup.find("img", attrs={"src": lambda s: s and "captcha" in s.lower()})

        if not img_tag:
            raise RuntimeError("錯誤: 在頁面中未找到驗證碼圖片。請檢查 LOGIN_PAGE_URL 是否正確，或頁面是否為動態渲染。")

        captcha_src = img_tag.get("src")
        captcha_url = urljoin(LOGIN_PAGE_URL, captcha_src)
        print(f"找到驗證碼 URL: {captcha_url}")

        img_resp = session.get(captcha_url, timeout=15)
        img_resp.raise_for_status()

        image = Image.open(BytesIO(img_resp.content))
        image.show()
        print("驗證碼已在系統預設圖片檢視器中打開。")

        # 4. 獲取使用者輸入
        username = input("請輸入學號 (j_username): ").strip()
        raw_password = input("請輸入密碼 (腳本將自動加密): ").strip()
        captcha = input("請輸入圖片中的驗證碼 (j_captcha): ").strip()

        # 5. 構造並提交表單
        client_password = build_client_password(raw_password)
        post_url = urljoin(BASE_URL, FORM_ACTION_PATH)

        form_data = {
            "j_username": username,
            "j_password": client_password,
            "j_captcha": captcha,
            "tokenValue": token_value
        }
        print("\n準備提交的表單數據 (密碼已加密):")
        print(form_data)

        print(f"正在向 {post_url} 提交登入請求...")
        resp = session.post(post_url, data=form_data, allow_redirects=True, timeout=15)
        resp.raise_for_status()

        # 6. 判斷登入是否成功，並提供自動診斷
        # 無論成功或失敗，都先將結果寫入檔案
        with open("login_response.html", "w", encoding="utf-8") as f:
            f.write(resp.text)

        # 檢查是否成功
        is_success = "login" not in resp.url and (
                    "我的主頁" in resp.text or "退出" in resp.text or "logout" in resp.text.lower())

        if is_success:
            print("\n✅ 登入成功!")
            print(f"當前頁面 URL: {resp.url}")
            # 將臨時回應檔案重新命名為成功頁面
            if os.path.exists("success_page.html"):
                os.remove("success_page.html")
            os.rename("login_response.html", "success_page.html")
            print("已將登入成功後的頁面保存為 success_page.html")
        else:
            print("\n❌ 登入失敗。")
            # 嘗試從回應中解析具體的錯誤訊息
            response_soup = BeautifulSoup(resp.text, "html.parser")
            # 根據之前提供的 HTML，錯誤訊息在 <div class="alert"> 中
            error_element = response_soup.find("div", class_="alert")

            if error_element and error_element.find("strong"):
                error_message = ''.join(error_element.find("strong").next_siblings).strip()
                print(f"偵測到伺服器錯誤訊息: \"{error_message}\"")

                if "密码错误" in error_message:
                    print(
                        ">>> 診斷: 密碼錯誤。請再次確認您輸入的密碼。如果密碼無誤，則可能是網站更改了加密方式，需要更新 build_client_password 函式。")
                elif "验证码" in error_message:
                    print(">>> 診斷: 驗證碼錯誤。請確認您輸入的驗證碼是否正確、區分大小寫且未過期。")
                elif "用户不存在" in error_message:
                    print(">>> 診斷: 使用者不存在。請檢查您的學號是否輸入正確。")
                else:
                    print(">>> 診斷: 發生未知錯誤，請查看 login_response.html 獲取詳細資訊。")
            else:
                print(">>> 未偵測到具體的錯誤訊息。")

            print("已將完整的伺服器回應寫入 login_response.html，請用瀏覽器打開此檔案以幫助偵錯。")

    except requests.exceptions.RequestException as e:
        print(f"\n網路請求錯誤: {e}")
    except Exception as e:
        print(f"\n發生未知錯誤: {e}")


if __name__ == "__main__":
    main()

