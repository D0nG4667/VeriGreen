import { expect, test } from "@playwright/test";

test.describe("VeriGreen borrower and command center flows", () => {
  test("/apply onboarding, locale/currency switch, bill upload, Green Switch toggle, and QR impact card", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/apply");
    await expect(page.getByText("1 / 3")).toBeVisible();
    await page.getByRole("button", { name: "Skip" }).click();

    await expect(page.getByText("Show us one bill. Get a green offer.")).toBeVisible();
    await page.getByLabel("Language", { exact: true }).selectOption("yo");
    await expect(page.getByText("Fi iwe ina kan han wa. Gba owo ti o rorun.")).toBeVisible();
    await page.getByLabel("Language", { exact: true }).selectOption("en");

    await page.getByLabel("Display currency", { exact: true }).selectOption("NGN");
    await expect(page.getByText("Display rate (2026-11-28): 1 USD = 1,580 NGN.")).toBeVisible();

    await page.getByLabel("Upload Photo / PDF").setInputFiles({
      name: "ikedp_solar_bill.txt",
      mimeType: "text/plain",
      buffer: Buffer.from(
        "IKEDP Solar Statement 1000 kWh at $0.18/kWh total $180.00 75% solar.",
        "utf-8",
      ),
    });
    await expect(page.getByText("Photo checked and deleted")).toBeVisible();

    await page.getByRole("button", { name: "Check", exact: true }).click();
    await expect(page.getByText("Your green credit result")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Checking your proof, step by step")).toBeVisible();
    await expect(page.getByRole("meter", { name: "Financial Readiness" })).toBeVisible();
    await expect(page.getByRole("meter", { name: "Resource Efficiency" })).toBeVisible();
    await expect(page.getByText("NGN 2,370,000").first()).toBeVisible();

    const firstSwitch = page.getByRole("switch").first();
    await expect(firstSwitch).toHaveAttribute("aria-checked", "false");
    await firstSwitch.click();
    await expect(firstSwitch).toHaveAttribute("aria-checked", "true");

    const acceptBtn = page.getByRole("button", { name: "Accept offer and lock proof" });
    await expect(acceptBtn).toBeEnabled({ timeout: 5_000 });
    await acceptBtn.click();
    await expect(page.getByText("Offer accepted. Your proof is locked in.")).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.locator('img[alt*="QR code"]')).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("/apply decline hides offer and catches mismatched bill arithmetic (SK_ARITH)", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/apply");
    await page.getByRole("button", { name: "Skip" }).click();

    await page.getByRole("button", { name: /Lagos Cold-Chain Solar/i }).click();
    await expect(page.getByRole("button", { name: "Decline" })).toBeVisible({ timeout: 15_000 });
    await page.getByRole("button", { name: "Decline" }).click();
    await expect(
      page.getByText(
        "You declined the offer. Nothing was disbursed and your decision is recorded.",
      ),
    ).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole("button", { name: "Accept offer and lock proof" })).toBeHidden();

    // Upload a bill with a $40 arithmetic mismatch (1000 * $0.14 = $140 != $180)
    await page.getByLabel("Upload Photo / PDF").setInputFiles({
      name: "mismatched_bill.txt",
      mimeType: "text/plain",
      buffer: Buffer.from(
        "Mismatched Utility Statement 1000 kWh at $0.14/kWh total $180.00 75% solar.",
        "utf-8",
      ),
    });
    await page.getByRole("button", { name: "Check", exact: true }).click();
    await expect(page.getByText("Skeptic: REFUTED")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Z3: UNSAT")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("home split-screen runs valid and forged proofs plus Judge Replay scenarios", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/");
    await expect(page.getByText("Show us one bill. Get a green offer.")).toBeVisible();

    await page.getByRole("button", { name: /Forged Diesel Spoof/i }).click();
    await expect(page.getByText("Z3: UNSAT")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Skeptic: REFUTED")).toBeVisible();
    await expect(page.getByText("We could not approve this offer yet")).toBeVisible();

    await page.getByRole("button", { name: /Lagos Cold-Chain Solar/i }).click();
    await expect(page.getByText("Z3: SAT")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Skeptic: SURVIVED")).toBeVisible();

    // Verify interactive Judge Replay strip playback
    await page
      .getByRole("button", { name: /Nairobi Solar Micro-Kiosk/i })
      .first()
      .click();
    await expect(page.getByText(/KEN/i).first()).toBeVisible();
    expect(errors).toEqual([]);
  });
});
