import pandas as pd
import pandas_ta as ta

# Create dummy data
data = pd.DataFrame({
    'Close': [100, 101, 102, 103, 104] * 10,
    'High': [105] * 50,
    'Low': [95] * 50,
    'Volume': [1000] * 50
})

print("--- Attempt 1: Extension ---")
try:
    data.ta.bbands(length=20, std=2.5, append=True)
    print("Cols:", [c for c in data.columns if 'BB' in c])
except Exception as e:
    print(e)

print("\n--- Attempt 2: Strategy ---")
# Reset
data = pd.DataFrame({'Close': [100]*50})
# ta.bbands returns a dataframe
bb = ta.bbands(data['Close'], length=20, std=2.5)
print("Cols:", bb.columns.tolist())
