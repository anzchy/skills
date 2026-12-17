async (page) => {
  const coursePage = new URL(page.url());
  const query = coursePage.hash.split("?")[1] ?? "";
  const courseId = new URLSearchParams(query).get("course_id");
  if (
    coursePage.origin !== "https://webapp.songy.info" ||
    !coursePage.hash.startsWith("#/courses/details?") ||
    !courseId || !/^\d+$/.test(courseId)
  ) {
    throw new Error("Select a Songy course details tab before collecting responses.");
  }

  const coursePath = `/v2/courses/${courseId}`;
  const observe = (pathname) => page.waitForResponse((response) => {
    const url = new URL(response.url());
    return url.origin === "https://bandu-api.songy.info" &&
      url.pathname === pathname && response.request().method() === "GET";
  }, { timeout: 30000 });

  const [[course, contents]] = await Promise.all([
    Promise.all([observe(coursePath), observe(`${coursePath}/contents`)]),
    page.reload({ waitUntil: "domcontentloaded" }),
  ]);
  for (const response of [course, contents]) {
    if (!response.ok()) {
      throw new Error(`Songy course request returned HTTP ${response.status()}. Check the selected browser's sign-in and course access.`);
    }
  }
  return { course: await course.json(), contents: await contents.json() };
}
