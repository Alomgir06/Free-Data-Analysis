// webR imports its own files by absolute path, which Node rejects on Windows ("c:\...").
import { registerHooks } from "node:module";
import { pathToFileURL } from "node:url";
registerHooks({
  resolve(spec, ctx, next) {
    return next(/^[a-zA-Z]:[\\/]/.test(spec) ? pathToFileURL(spec).href : spec, ctx);
  },
});
