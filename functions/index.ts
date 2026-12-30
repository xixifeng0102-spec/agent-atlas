import {
  BackendError,
  createDatabaseClient,
  createSiteContext,
  errorResponse,
  requireUser,
} from "./_qoder/backend.mjs";
import { application } from "./atlas.mjs";

const handle = application({
  db: createDatabaseClient(),
  requireUser,
  BackendError,
  env: { get: (name: string) => Deno.env.get(name) },
});
Deno.serve(async (request) => {
  let context;
  try {
    context = createSiteContext(request);
    return await handle(context);
  } catch (error) {
    return errorResponse(error, context?.requestId);
  }
});