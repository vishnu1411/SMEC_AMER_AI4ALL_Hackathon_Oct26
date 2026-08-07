/**
 * render_diagram.mjs — drive the locally-built Azure Architecture Diagram Builder
 * MCP server over stdio and write the SVG.
 *
 * The hosted server is returning "No valid session", so we run the same code
 * locally instead of hand-rolling a renderer. Same tool, same icon set, same
 * dagre layout — just a local transport.
 *
 *   node render_diagram.mjs <path-to-dist/index.js> <output.svg>
 */

import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import fs from "node:fs";
import path from "node:path";

const [, , serverPath, outPath] = process.argv;

const services = [
  { name: "NYC TLC Open Data", type: "Azure Blob Storage", groupId: "src",
    description: "Public NYC Taxi parquet. 1.5B rows, no credentials." },

  { name: "Bronze Lakehouse", type: "Microsoft Fabric", groupId: "t1",
    description: "D02. Raw rows exactly as they arrive, plus lineage columns." },
  { name: "Silver Lakehouse", type: "Microsoft Fabric", groupId: "t1",
    description: "D03. Nine counted quality rules, deterministic dedupe, borough enrichment." },
  { name: "Gold Lakehouse", type: "Microsoft Fabric", groupId: "t1",
    description: "D04. fact_trip at full grain plus four conformed dimensions." },

  { name: "Express Setup Notebook", type: "Azure Databricks", groupId: "t2",
    description: "F01. Optional single notebook that bootstraps Gold if Track 1 was skipped." },
  { name: "Fabric Data Agent", type: "Microsoft Fabric", groupId: "t2",
    description: "F02. Natural language to SQL over Gold, published as an MCP server." },

  { name: "Foundry Playground", type: "App Service", groupId: "t3",
    description: "Where the user asks the question." },
  { name: "Foundry Agent Service", type: "Azure AI Foundry", groupId: "t3",
    description: "A01. Orchestrates the run and acts as the MCP client." },
  { name: "Model Deployment", type: "Azure OpenAI", groupId: "t3",
    description: "A01. Decides whether to call the tool and writes the final answer." },

  { name: "Microsoft Entra ID", type: "Microsoft Entra ID", groupId: "gov",
    description: "A02. Identity passthrough decides which rows come back." },
  { name: "Application Insights", type: "Application Insights", groupId: "gov",
    description: "A02. One question produces one correlated trace." },
  { name: "Audit Log", type: "Log Analytics", groupId: "gov",
    description: "A02. Append-only record of who asked and which identity ran it." },
];

const connections = [
  { from: "NYC TLC Open Data", to: "Bronze Lakehouse", label: "Ingest raw partitioned parquet", type: "sync" },
  { from: "Bronze Lakehouse", to: "Silver Lakehouse", label: "Clean, deduplicate and enrich", type: "sync" },
  { from: "Silver Lakehouse", to: "Gold Lakehouse", label: "Build dimensional star schema", type: "sync" },
  { from: "Express Setup Notebook", to: "Gold Lakehouse", label: "Bootstrap Gold in one run", type: "optional" },
  { from: "Gold Lakehouse", to: "Fabric Data Agent", label: "Expose five selected tables", type: "sync" },
  { from: "Fabric Data Agent", to: "Gold Lakehouse", label: "Execute generated SQL as caller", type: "sync" },
  { from: "Foundry Playground", to: "Foundry Agent Service", label: "Submit a business question", type: "sync" },
  { from: "Foundry Agent Service", to: "Model Deployment", label: "Decide whether to call tool", type: "sync" },
  { from: "Foundry Agent Service", to: "Fabric Data Agent", label: "Call tool over MCP transport", type: "sync" },
  { from: "Microsoft Entra ID", to: "Foundry Agent Service", label: "Issue bearer token for Fabric", type: "sync" },
  { from: "Foundry Agent Service", to: "Application Insights", label: "Emit spans per run and tool call", type: "async" },
  { from: "Foundry Agent Service", to: "Audit Log", label: "Record acting identity and outcome", type: "async" },
];

const groups = [
  { id: "src", label: "Source data" },
  { id: "t1", label: "Track 1 - Data Platform (D01-D04)" },
  { id: "t2", label: "Track 2 - Data Agent (F01-F02)" },
  { id: "t3", label: "Track 3 - Agent Platform (A01-A02)" },
  { id: "gov", label: "Identity, traceability and governance (A02)" },
];

const client = new Client({ name: "hackathon-diagram", version: "1.0.0" }, { capabilities: {} });
const transport = new StdioClientTransport({ command: process.execPath, args: [serverPath] });
await client.connect(transport);

const tools = await client.listTools();
console.log("tools available:", tools.tools.map((t) => t.name).join(", "));

const result = await client.callTool({
  name: "render_diagram",
  arguments: {
    title: "SMEC AMER AI4ALL Hackathon - raw open data to a governed AI agent",
    services,
    connections,
    groups,
    direction: "TB",
    format: "svg",
    theme: "dark",
    region: "none",
    author: "Vishnu Venugopalan",
    generatedBy: "Azure Architecture Diagram Builder (local MCP server)",
  },
});

const text = (result.content ?? [])
  .filter((c) => c.type === "text")
  .map((c) => c.text)
  .join("\n");

const start = text.indexOf("<svg");
const end = text.lastIndexOf("</svg>");
if (start === -1 || end === -1) {
  console.error("no SVG in response. First 800 chars:\n", text.slice(0, 800));
  process.exit(1);
}

const svg = text.slice(start, end + 6);
fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, svg, "utf8");
console.log(`wrote ${outPath} (${Math.round(svg.length / 1024)} KB)`);

await client.close();
