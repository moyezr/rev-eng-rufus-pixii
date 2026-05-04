const fs = require("fs")


const data = fs.readFileSync("./products.json", "utf-8")
const queries_data = fs.readFileSync("./queries.json", "utf-8")

console.log(JSON.parse(data).length);
console.log("Queries Length: ", JSON.parse(queries_data).length);