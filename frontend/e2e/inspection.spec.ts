import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

function fixture(dir: string, request?: string) {
  const python =
    process.env.INSPECTAI_TEST_PYTHON ||
    (process.platform === "win32" ? "../.venv/Scripts/python.exe" : "python");
  execFileSync(python, [
    "../tests/browser_fixture.py",
    dir,
    ...(request ? [request] : []),
  ]);
}
test("upload, export, import the correct batch, compare evidence and reload history", async ({
  page,
}, info) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const out = info.outputDir;
  fixture(out);
  const image = (name: string) => ({
    name,
    mimeType: "image/png",
    buffer: readFileSync(resolve(out, "sample.png")),
  });
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await expect(page.getByText("Local API connected")).toBeVisible();
  const input = page.locator("#inspection-files");
  await input.setInputFiles([
    image("first.png"),
    image("second.png"),
    image("remove.png"),
  ]);
  await page.getByRole("button", { name: "Remove remove.png" }).click();
  await expect(page.locator(".queue-row")).toHaveCount(2);
  await page.getByRole("button", { name: /Create request/ }).click();
  await expect(page.getByText(/Request created for 2 images/)).toBeVisible();
  await expect(page.locator(".queue-row")).toHaveCount(0);
  const download = page.waitForEvent("download", { timeout: 15000 });
  const exported = page.waitForResponse((r) =>
    r.url().includes("/inspections/export?"),
  );
  await page.getByRole("button", { name: "Export request ZIP" }).click();
  const response = await exported;
  expect(response.status()).toBe(200);
  const zip = await download;
  expect(zip.suggestedFilename()).toMatch(
    /^inspectai-request-[a-f0-9]{32}\.zip$/,
  );
  await zip.saveAs(resolve(out, "request.zip"));
  fixture(out, resolve(out, "request.zip"));
  await input.setInputFiles(image("other.png"));
  await page.getByRole("button", { name: /Create request/ }).click();
  await expect(page.getByText(/Request created for 1 image/)).toBeVisible();
  const result = page.locator("#result-package");
  await result.setInputFiles(resolve(out, "result.zip"));
  await expect(page.getByText(/Imported 2 verified results/)).toBeVisible();
  const batch = page.getByLabel("Request image");
  await batch.selectOption({ label: "first.png" });
  await expect(page.getByText("Visual anomaly found")).toBeVisible();
  for (const name of ["Original", "Heatmap", "Overlay"]) {
    await page.getByRole("tab", { name }).click();
    const img = page.locator(".image-stage img");
    await expect(img).toHaveAttribute(
      "src",
      new RegExp("/assets/" + name.toLowerCase() + "$"),
    );
    await expect
      .poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth))
      .toBe(48);
  }
  await batch.selectOption({ label: "second.png" });
  await expect(page.getByText("No anomaly detected")).toBeVisible();
  await result.setInputFiles(resolve(out, "result.zip"));
  await expect(page.getByText(/already imported/)).toBeVisible();
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "History" }).click();
  await page.getByLabel("Filter inspections").selectOption("anomalous");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "first.png" }).click();
  await expect(page.getByText("Visual anomaly found")).toBeVisible();
  const reportDownload = page.waitForEvent("download", { timeout: 10000 });
  await page.getByText("Download report").click();
  const report = await reportDownload;
  await report.saveAs(resolve(out, "report.json"));
  expect(
    JSON.parse(readFileSync(resolve(out, "report.json"), "utf8")).decision,
  ).toBe("anomalous");
  await page.getByRole("button", { name: "Evaluation" }).click();
  await page
    .locator("input[type=file]")
    .setInputFiles(resolve(out, "evaluation.zip"));
  await expect(page.getByText(/Smoke run ·/)).toBeVisible();
  await page.getByRole("button", { name: "Models" }).click();
  await expect(page.getByText("bottle inspection model")).toBeVisible();
  expect(errors).toEqual([]);
});
test("mobile layout and invalid image and result errors", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(page.getByText("Connected", { exact: true })).toBeAttached();
  const broken = {
    name: "broken.png",
    mimeType: "image/png",
    buffer: Buffer.from("invalid"),
  };
  await page.locator("#inspection-files").setInputFiles(broken);
  await page.getByRole("button", { name: /Create request/ }).click();
  await expect(page.getByRole("status")).toContainText("valid PNG or JPEG");
  await page.getByRole("button", { name: "Clear queue" }).click();
  await page.locator("#result-package").setInputFiles({
    ...broken,
    name: "broken.zip",
    mimeType: "application/zip",
  });
  await expect(page.getByRole("status")).toContainText(
    "Invalid inspection archive",
  );
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
});

test("run the exported trained Bottle model offline in Brave", async ({
  page,
}) => {
  test.setTimeout(360000);
  await page.goto("/");
  const popup = async () => {
    await page.getByRole("button", { name: "API", exact: true }).click();
    await expect(page.getByRole("dialog")).toContainText(/isn’t hosted online/);
    await page.getByRole("button", { name: "Use offline version" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  };
  await popup();
  await page.getByRole("button", { name: "Local CPU" }).click();
  await expect(
    page.getByRole("link", { name: "Open offline demo" }),
  ).toHaveAttribute("href", "./trained-model/InspectAI.html");
  await page.route("**/*", async (route) => {
    if (new URL(route.request().url()).host === "127.0.0.1:5174") {
      await route.continue();
    } else {
      await route.abort();
    }
  });
  await page.goto("/trained-model/InspectAI.html");
  await popup();
  await expect(
    page.getByText("Saved Bottle model 487218b9475041c6-v1"),
  ).toBeVisible();
  for (const [label, decision] of [
    ["Intact rim", "Within normal range"],
    ["Broken rim", "Anomaly detected"],
    ["Small break", /Within normal range|Anomaly detected/],
    ["Contamination", /Within normal range|Anomaly detected/],
  ] as const) {
    await page.getByRole("button", { name: label, exact: true }).click();
    await expect(page.locator("#name")).toHaveText(label);
    await expect
      .poll(async () => await page.locator("#decision").textContent(), {
        timeout: 150000,
      })
      .toMatch(typeof decision === "string" ? new RegExp("^" + decision + "$") : decision);
  }
  const image = async (color: string) => {
    const base64 = await page.evaluate((fill) => {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 224;
      const context = canvas.getContext("2d")!;
      context.fillStyle = fill;
      context.fillRect(0, 0, 224, 224);
      return canvas.toDataURL("image/png").split(",")[1];
    }, color);
    return {
      name: "synthetic.png",
      mimeType: "image/png",
      buffer: Buffer.from(base64, "base64"),
    };
  };
  await page.locator("#files").setInputFiles(await image("#aaa"));
  await expect
    .poll(async () => await page.locator("#decision").textContent(), {
      timeout: 150000,
    })
    .toMatch(/Within normal range|Anomaly detected/);
  await page.locator("#files").setInputFiles(await image("#444"));
  await expect
    .poll(async () => await page.locator("#decision").textContent(), {
      timeout: 150000,
    })
    .toMatch(/Within normal range|Anomaly detected/);
  await expect(page.locator("#score")).not.toHaveText("—");
  await page.locator("#show").click();
  await expect(page.locator("#show")).toHaveAttribute("aria-pressed", "true");
  await page.setViewportSize({ width: 375, height: 800 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
});
