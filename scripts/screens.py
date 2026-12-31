from playwright.sync_api import sync_playwright
import sys, os


def capture():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, executable_path=os.getenv("ATLAS_BROWSER")
        )
        p = browser.new_page(
            viewport={"width": 1440, "height": 990}, device_scale_factor=1
        )
        errors = []
        p.on("pageerror", lambda e: errors.append(e.stack))
        p.on(
            "console",
            lambda x: print(x.type, x.text[:150]) if x.type == "error" else None,
        )

        def snap(file):
            p.wait_for_timeout(1050)
            p.screenshot(path="docs/img/" + file + ".png", full_page=True)

        def button(s):
            p.get_by_role("button", name=s, exact=True).first.click(timeout=5000)

        p.goto("http://127.0.0.1:8787/", wait_until="networkidle")
        p.locator(".bubble").first.wait_for(timeout=6000)
        snap("01-chat")
        if "first" in sys.argv:
            return
        button("Cypher")
        snap("02-cypher")
        button("Cypher")
        button("对话记录")
        p.locator(".dropdown button").nth(1).click()
        snap("03-follow")
        button("对话记录")
        p.locator(".dropdown button").nth(2).click()
        snap("04-partners")
        button("图谱探索")
        p.locator(".explore canvas").first.wait_for()
        p.locator(".field input").fill("克鲁格")
        p.locator(".people button").first.click()
        p.locator("select").first.select_option("path")
        p.get_by_text("最短合作路径共", exact=False).wait_for()
        snap("05-path")
        p.locator(".field input").fill("克鲁格")
        p.locator(".people button").first.click()
        p.locator("select").first.select_option("compare")
        p.get_by_text("年均", exact=False).first.wait_for()
        snap("12-compare")
        button("科研分析")
        p.locator(".rank").first.wait_for()
        snap("06-ranking")
        button("仅看跨学科")
        p.locator(".rank").first.click()
        p.locator(".evidence").first.wait_for()
        p.wait_for_timeout(500)
        p.screenshot(path="docs/img/07-detail.png")
        button("数据与评估")
        snap("08-quality")
        button("实时核对")
        p.locator(".verify tbody tr").last.wait_for()
        assert p.locator(".verify tbody tr").count() == 13
        p.screenshot(path="docs/img/10-import.png")
        button("知识问答")
        button("新对话")
        p.get_by_title("切换模型或规则解析").click()
        p.get_by_label("问题", exact=True).fill("屠呦呦和爱因斯坦共同发表过哪些论文？")
        button("发送")
        p.get_by_text("当前数据范围内没有匹配记录", exact=False).wait_for()
        snap("11-empty")
        p.evaluate("localStorage.removeItem('atlas-session')")
        button("知识问答")
        p.set_viewport_size({"width": 390, "height": 844})
        p.reload(wait_until="networkidle")
        snap("09-mobile")
        print("mobile width", p.locator("body").evaluate("(e)=>e.scrollWidth"))
        browser.close()
        assert not errors, errors


if __name__ == "__main__":
    capture()
