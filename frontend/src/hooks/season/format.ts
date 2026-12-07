// A number with a sign. A value that rounds to zero shows as 0, never as -0.
export const signed = (value: number, digits = 1) => {
    const text = value.toFixed(digits);
    if (Number(text) === 0) return (0).toFixed(digits);
    return value > 0 ? `+${text}` : text;
};

// A predicted value with its range, for example "21.4 (18-26)".
export const withRange = (value: number, spread: number) =>
    `${value.toFixed(1)} (${Math.max(0, Math.round(value - spread))}-${Math.round(value + spread)})`;
