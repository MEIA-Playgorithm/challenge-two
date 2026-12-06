// Dates are ISO strings ("2025-10-21"). All maths use UTC so the time zone does not matter.
export const formatDate = (date: string) =>
    new Date(date).toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric", year: "numeric" });

export const formatMonth = (year: number, month: number) =>
    new Date(Date.UTC(year, month, 1)).toLocaleDateString("en-US", { timeZone: "UTC", month: "long", year: "numeric" });
