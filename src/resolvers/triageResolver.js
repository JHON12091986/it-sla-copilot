const Resolver = require("@forge/resolver").default;
const { evaluateTriage } = require("../triage/engine");

const resolver = new Resolver();

resolver.define("triageTicket", async ({ payload }) => {
  const input = payload || {};
  const result = evaluateTriage(input);

  return {
    input,
    triage: result,
    generatedAt: new Date().toISOString()
  };
});

exports.handler = resolver.getDefinitions();
