export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname !== "/") {
      return new Response("Not found", { status: 404 });
    }
    const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Marathon Myanmar Recruitment</title>
  <style>
    body{margin:0;font-family:Segoe UI,Arial,sans-serif;background:#f5f7fa;color:#172b4d}
    main{max-width:760px;margin:48px auto;padding:0 20px}
    .card{background:white;border:1px solid #e2e8f0;border-radius:14px;padding:28px}
    h1{margin-top:0}
    a{display:inline-block;margin:8px 8px 8px 0;padding:11px 16px;border-radius:8px;background:#075985;color:white;text-decoration:none}
    .secondary{background:#334155}
  </style>
</head>
<body><main><div class="card">
  <h1>Marathon Myanmar Recruitment</h1>
  <p>Recruitment landing page and candidate application access.</p>
  <a href="https://tally.so/r/LDWAN1">Apply / Submit CV</a>
  <a class="secondary" href="mailto:zinminhtet@marathonmyanmar.com">Email HR</a>
  <a class="secondary" href="https://github.com/zinminhtet-collab/hr-recruitment-cv-search">View source</a>
</div></main></body></html>`;
    return new Response(html, {
      status: 200,
      headers: { "content-type": "text/html; charset=utf-8" },
    });
  },
};
