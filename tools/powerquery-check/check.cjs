// Official Power Query/M lexical and syntax check (not data refresh).
const fs = require("node:fs");
const { DefaultSettings, TaskUtils } = require("@microsoft/powerquery-parser");

async function main() {
  if (process.argv.length !== 3) throw new Error("Usage: node check.cjs path/to/model.bim");
  const model = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  let count = 0;
  for (const table of model.model.tables) {
    for (const partition of table.partitions) {
      if (partition.source.type !== "m") continue;
      const expression = partition.source.expression;
      const result = await TaskUtils.tryLexParse(DefaultSettings,
        Array.isArray(expression) ? expression.join("\n") : expression);
      if (result.resultKind !== "Ok") {
        console.error(result.error);
        throw new Error("Invalid M expression in " + table.name + "/" + partition.name);
      }
      console.log("Parsed Power Query partition:", table.name + "/" + partition.name);
      count += 1;
    }
  }
  if (!count) throw new Error("No Power Query partition found");
  console.log("Power Query syntax checks passed:", count);
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
