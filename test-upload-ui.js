/**
 * E2E test: Verify the compact/collapsible upload panel UI.
 *
 * Run:  node test-upload-ui.js
 *
 * The test opens chat.html directly (no server needed) and checks:
 * 1. Upload panel starts collapsed (compact).
 * 2. Chat/answers area is the dominant element on screen.
 * 3. Expand/collapse toggle works and updates aria attributes.
 * 4. Inline "+ Add PDF" button is visible when collapsed.
 * 5. Dropzone is hidden when collapsed, visible when expanded.
 * 6. File count badge updates correctly.
 * 7. Responsive: panel stays compact at narrow viewport.
 */

const puppeteer = require('puppeteer');
const path = require('path');

const CHAT_HTML = 'file:///' + path.resolve(__dirname, 'chat.html').replace(/\\/g, '/');

let browser;
let exitCode = 0;

function assert(condition, label) {
    if (condition) {
        console.log(`  PASS: ${label}`);
    } else {
        console.error(`  FAIL: ${label}`);
        exitCode = 1;
    }
}

(async () => {
    try {
        browser = await puppeteer.launch({ headless: true, args: ['--no-sandbox'] });
        const page = await browser.newPage();
        await page.setViewport({ width: 1280, height: 800 });
        await page.goto(CHAT_HTML, { waitUntil: 'domcontentloaded' });

        // Wait a moment for animations
        await new Promise(r => setTimeout(r, 800));

        // ---- Test 1: Panel starts collapsed ----
        console.log('\n--- Upload Panel Compact Tests ---');
        const panelHasExpanded = await page.$eval('#uploadPanel', el => el.classList.contains('expanded'));
        assert(!panelHasExpanded, 'Upload panel starts collapsed');

        // ---- Test 2: Chat container takes most of the viewport ----
        const chatHeight = await page.$eval('#chatContainer', el => el.getBoundingClientRect().height);
        const viewportHeight = 800;
        assert(chatHeight > viewportHeight * 0.4, `Chat area is dominant (${Math.round(chatHeight)}px > 40% of viewport)`);

        // ---- Test 3: Upload body is hidden when collapsed ----
        const bodyHidden = await page.$eval('#uploadBody', el => {
            const style = window.getComputedStyle(el);
            return style.maxHeight === '0px' || style.overflow === 'hidden';
        });
        assert(bodyHidden, 'Upload body is hidden when collapsed');

        // ---- Test 4: Inline "+ Add PDF" button is visible when collapsed ----
        const inlineBtnVisible = await page.$eval('#uploadInlineBtn', el => {
            const rect = el.getBoundingClientRect();
            return rect.height > 0 && rect.width > 0;
        });
        assert(inlineBtnVisible, 'Inline "+ Add PDF" button is visible when collapsed');

        // ---- Test 5: Aria attributes are correct when collapsed ----
        const ariaExpanded = await page.$eval('#uploadHeaderToggle', el => el.getAttribute('aria-expanded'));
        assert(ariaExpanded === 'false', 'aria-expanded is "false" when collapsed');

        const ariaHidden = await page.$eval('#uploadBody', el => el.getAttribute('aria-hidden'));
        assert(ariaHidden === 'true', 'Upload body aria-hidden is "true" when collapsed');

        // ---- Test 6: Click header to expand ----
        await page.click('#uploadHeaderToggle');
        await new Promise(r => setTimeout(r, 500));

        const panelExpandedAfterClick = await page.$eval('#uploadPanel', el => el.classList.contains('expanded'));
        assert(panelExpandedAfterClick, 'Panel expands after clicking header');

        const ariaExpandedAfter = await page.$eval('#uploadHeaderToggle', el => el.getAttribute('aria-expanded'));
        assert(ariaExpandedAfter === 'true', 'aria-expanded is "true" after expanding');

        // ---- Test 7: Dropzone is visible when expanded ----
        const dropzoneVisible = await page.$eval('#uploadDropzone', el => {
            const rect = el.getBoundingClientRect();
            return rect.height > 0;
        });
        assert(dropzoneVisible, 'Dropzone is visible when expanded');

        // ---- Test 8: Click header again to collapse ----
        await page.click('#uploadHeaderToggle');
        await new Promise(r => setTimeout(r, 500));

        const panelCollapsedAgain = await page.$eval('#uploadPanel', el => !el.classList.contains('expanded'));
        assert(panelCollapsedAgain, 'Panel collapses after second click');

        // ---- Test 9: File count badge displays ----
        const fileCountText = await page.$eval('#uploadFileCount', el => el.textContent.trim());
        assert(fileCountText.includes('files') || fileCountText.includes('file'), `File count badge visible ("${fileCountText}")`);

        // ---- Test 10: Responsive - narrow viewport ----
        console.log('\n--- Responsive Tests ---');
        await page.setViewport({ width: 375, height: 667 });
        await new Promise(r => setTimeout(r, 300));

        const panelStillCompact = await page.$eval('#uploadPanel', el => !el.classList.contains('expanded'));
        assert(panelStillCompact, 'Panel remains compact on mobile viewport');

        const mobileChatHeight = await page.$eval('#chatContainer', el => el.getBoundingClientRect().height);
        assert(mobileChatHeight > 200, `Chat area still visible on mobile (${Math.round(mobileChatHeight)}px)`);

        // ---- Test 11: Keyboard accessibility ----
        console.log('\n--- Accessibility Tests ---');
        await page.setViewport({ width: 1280, height: 800 });
        await page.focus('#uploadHeaderToggle');
        await page.keyboard.press('Enter');
        await new Promise(r => setTimeout(r, 500));

        const expandedViaKeyboard = await page.$eval('#uploadPanel', el => el.classList.contains('expanded'));
        assert(expandedViaKeyboard, 'Panel expands via Enter key on header');

        await page.keyboard.press('Enter');
        await new Promise(r => setTimeout(r, 500));

        const collapsedViaKeyboard = await page.$eval('#uploadPanel', el => !el.classList.contains('expanded'));
        assert(collapsedViaKeyboard, 'Panel collapses via Enter key on header');

        console.log('\n--- Summary ---');
        if (exitCode === 0) {
            console.log('All tests passed!');
        } else {
            console.log('Some tests failed.');
        }

    } catch (err) {
        console.error('Test error:', err);
        exitCode = 1;
    } finally {
        if (browser) await browser.close();
        process.exit(exitCode);
    }
})();
