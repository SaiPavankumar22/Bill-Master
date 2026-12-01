/** dd/mm/yy in shop time — the date format every bill carries. */
export function billDate(iso: string): string {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata', day: '2-digit', month: '2-digit', year: '2-digit',
  }).formatToParts(new Date(iso));
  const part = (type: string) => parts.find(value => value.type === type)?.value || '';
  return `${part('day')}/${part('month')}/${part('year')}`;
}

/** Just the clock time of a bill, payment or ledger entry. */
export function billTime(iso: string): string {
  return new Date(iso).toLocaleTimeString('en-IN', {
    hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
  }).toUpperCase();
}
