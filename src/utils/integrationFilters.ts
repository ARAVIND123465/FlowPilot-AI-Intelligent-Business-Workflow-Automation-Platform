import type {
  IntegrationFilterCategory,
  IntegrationItem,
} from '../data/mockIntegrations'

export function filterIntegrations(
  items: IntegrationItem[],
  search: string,
  category: IntegrationFilterCategory,
): IntegrationItem[] {
  const query = search.trim().toLowerCase()

  return items.filter((item) => {
    const matchesCategory = category === 'All' || item.category === category
    if (!matchesCategory) return false

    if (!query) return true
    return (
      item.name.toLowerCase().includes(query) ||
      item.description.toLowerCase().includes(query) ||
      item.category.toLowerCase().includes(query)
    )
  })
}

