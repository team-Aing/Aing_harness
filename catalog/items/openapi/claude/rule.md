---
paths:
  - "**/*openapi*.{yaml,yml,json}"
  - "**/*swagger*.{yaml,yml,json}"
  - "**/openapi/**"
  - "**/swagger/**"
---
# OpenAPI

- First find out which side is the source: a hand-written spec, or a spec generated from code.
  If generated, change the code and regenerate. Do not edit the output.
- Change the spec and the implementation in the same change, including status codes, required
  fields, nullability, auth and pagination.
- Keep `operationId` unique and stable. Renaming it renames methods in generated clients.
- Reuse schemas under `components` instead of copying them inline. Before editing a shared
  schema, search for every operation that references it.
- Document the error responses each operation can really return, in the project's error shape.
- Treat these as breaking: removing or renaming a path, field or parameter, adding a required
  request field, changing a type or format, and narrowing accepted values. Adding a response
  enum value can also break clients. Ask before making a breaking change.
- Write syntax that matches the declared `openapi` or `swagger` version. Nullability differs
  between versions.
- Regenerate clients and server stubs with the project's command, and never hand-edit them.
- Validate with the project's lint or validation command. If there is none, say so.
