"""
Explore the new GolfGenius tournament page structure after GGID login.
Saves HTML snapshots so we can update the scraper.
"""
import asyncio
from playwright.async_api import async_playwright

PAGE_URL = "https://www.golfgenius.com/pages/12437492655942813923"
GGID = "DF2026"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)  # visible so we can see what happens
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = await ctx.new_page()

        print(f"Navigating to {PAGE_URL}")
        await page.goto(PAGE_URL, wait_until="networkidle")

        # Save initial page
        with open("explore_1_initial.html", "w", encoding="utf-8") as f:
            f.write(await page.content())
        print("Saved explore_1_initial.html")
        await page.screenshot(path="explore_1_initial.png")

        # Look for GGID input
        print("\n--- Looking for GGID input ---")
        inputs = await page.query_selector_all("input")
        for inp in inputs:
            name = await inp.get_attribute("name") or ""
            placeholder = await inp.get_attribute("placeholder") or ""
            itype = await inp.get_attribute("type") or ""
            print(f"  input: type={itype} name={name} placeholder={placeholder}")

        # Try to find and fill GGID field
        ggid_input = await page.query_selector("input[name='ggid'], input[placeholder*='GGID'], input[placeholder*='ggid'], input[id*='ggid'], input[id*='GGID']")
        if not ggid_input:
            # try any text input
            ggid_input = await page.query_selector("input[type='text'], input[type='password'], input:not([type])")

        if ggid_input:
            print(f"Found input, entering GGID: {GGID}")
            await ggid_input.fill(GGID)
            await page.screenshot(path="explore_2_ggid_entered.png")

            # Look for submit button
            submit = await page.query_selector("input[type='submit'], button[type='submit'], button")
            if submit:
                txt = await submit.inner_text() if await submit.inner_text() else "?"
                print(f"Clicking submit: '{txt}'")
                await submit.click()
                await page.wait_for_load_state("networkidle")
        else:
            print("No GGID input found on initial page")

        # Save post-login page
        with open("explore_2_after_login.html", "w", encoding="utf-8") as f:
            f.write(await page.content())
        print("Saved explore_2_after_login.html")
        await page.screenshot(path="explore_2_after_login.png")
        print(f"URL now: {page.url}")

        # Look for Results in menu
        print("\n--- Looking for Results link ---")
        links = await page.query_selector_all("a")
        for link in links:
            txt = (await link.inner_text()).strip()
            href = await link.get_attribute("href") or ""
            if txt:
                print(f"  link: '{txt}' -> {href}")

        results_link = await page.query_selector("a:has-text('Results'), a:has-text('results'), li:has-text('Results') a")
        if results_link:
            href = await results_link.get_attribute("href") or ""
            txt = (await results_link.inner_text()).strip()
            print(f"\nClicking Results link: '{txt}' -> {href}")
            await results_link.click()
            await page.wait_for_load_state("networkidle")
        else:
            print("No Results link found — check screenshot")

        # Save results page
        with open("explore_3_results.html", "w", encoding="utf-8") as f:
            f.write(await page.content())
        print("Saved explore_3_results.html")
        await page.screenshot(path="explore_3_results.png")
        print(f"URL now: {page.url}")

        # Print any iframes
        frames = page.frames
        print(f"\n--- Frames ({len(frames)}) ---")
        for fr in frames:
            print(f"  {fr.url}")

        # Check for iframe content
        for fr in frames:
            if fr.url and fr.url != page.url and "golfgenius" in fr.url:
                print(f"\nSaving iframe content from: {fr.url}")
                with open("explore_4_iframe.html", "w", encoding="utf-8") as f:
                    f.write(await fr.content())
                print("Saved explore_4_iframe.html")

        print("\nDone. Check the explore_*.html and explore_*.png files.")
        await browser.close()

asyncio.run(main())
