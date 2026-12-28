using System;
using System.IO;
using System.Linq;
using Microsoft.AnalysisServices;
using Microsoft.AnalysisServices.Tabular;
using TOM = Microsoft.AnalysisServices.Tabular.JsonSerializer;

if (args.Length != 1)
{
    Console.Error.WriteLine("Usage: modelcheck path/to/model.bim");
    return 2;
}
var modelPath = args[0];
var db = TOM.DeserializeDatabase(File.ReadAllText(modelPath), null, CompatibilityMode.PowerBI);
var table = db.Model.Tables.Find("Dashboard Sales");
if (table == null || db.Model.Tables.Count != 1 || table.Columns.Count != 8 ||
    table.Measures.Count != 6 || table.Partitions.Count != 1 ||
    table.Partitions[0].Source is not MPartitionSource ||
    table.Partitions[0].Mode != ModeType.Import)
{
    Console.Error.WriteLine("Unexpected table, measure, column, or partition metadata");
    return 1;
}
var roundTrip = TOM.SerializeDatabase(db);
_ = TOM.DeserializeDatabase(roundTrip, null, CompatibilityMode.PowerBI);
Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new {
    status = "passed", compatibilityLevel = db.CompatibilityLevel,
    tables = db.Model.Tables.Count, columns = table.Columns.Select(c => new {c.Name, type = c.DataType.ToString()}).ToArray(),
    measures = table.Measures.Select(m => m.Name).ToArray(),
    importMode = table.Partitions[0].Mode.ToString(), roundTrip = true
}));
return 0;
