import { Refused } from "./errors.js";
import { readJson } from "./store.js";

export function loadArticles(folder) {
  return readJson(folder, "articles.json");
}

export function findArticle(articles, id) {
  const article = articles.find((each) => each.id === id);
  if (!article) throw new Refused("unknown-article", `there is no article ${id}`);
  return article;
}
