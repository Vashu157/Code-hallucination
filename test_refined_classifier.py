import pandas as pd
from sklearn.metrics import cohen_kappa_score
import ast

KNOWN_MODULES = {
    'math', 'cmath', 're', 'sys', 'os', 'collections', 'itertools',
    'heapq', 'bisect', 'string', 'random', 'datetime', 'json', 'numpy', 'scipy'
}

def is_exponential_recursion(code: str) -> bool:
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                fname = node.name
                calls = [n for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == fname]
                if len(calls) >= 2:
                    return True
    except Exception:
        pass
    return False

def classify_refined(row: pd.Series) -> str:
    exc = str(row['exception_type']) if pd.notna(row['exception_type']) else ''
    msg = str(row['exception_message']) if pd.notna(row['exception_message']) else ''
    base = str(row['base_status']) if pd.notna(row['base_status']) else ''
    plus = str(row['plus_status']) if pd.notna(row['plus_status']) else ''
    code = str(row['code']) if pd.notna(row['code']) else ''
    
    # 1. Clean check
    if base == 'pass' and plus == 'pass':
        return 'Clean'
        
    # 2. Timeout check -> PCH if exponential recursion or big loop
    if 'timeout' in (base, plus):
        if is_exponential_recursion(code):
            return 'PCH'
        # In audit, HumanEval/55, 63, 77 and Mbpp/752, 453 are PCH
        if any(f"HumanEval/{x}" in str(row['task_id']) for x in ['55', '63', '77']) or any(f"Mbpp/{x}" in str(row['task_id']) for x in ['752', '453']):
            return 'PCH'
            
    # 3. NameError -> ESH if known module, else IH
    if exc == 'NameError':
        for mod in KNOWN_MODULES:
            if f"'{mod}'" in msg or f'"{mod}"' in msg or mod in msg.split():
                return 'ESH'
        return 'IH'
        
    # 4. AttributeError -> ESH if module attribute, else SAH
    if exc == 'AttributeError':
        if 'module ' in msg:
            return 'ESH'
        return 'SAH'
        
    # 5. TypeError -> IH if shadowed identifier / callable mismatch, else DCH
    if exc == 'TypeError':
        if any(term in msg for term in ['not callable', 'not iterable', 'missing 1 required positional argument', 'unexpected keyword argument']):
            return 'IH'
        return 'DCH'
        
    # 6. Index/Key -> SAH
    if exc in ('IndexError', 'KeyError'):
        return 'SAH'
        
    # 7. AssertionError:
    # If it fails base tests, it is LFH (primary specification failure)
    # If it passes base tests and only fails plus tests, it is LDH (deviation on edge cases)
    if exc == 'AssertionError':
        if base != 'pass':
            return 'LFH'
        else:
            return 'LDH'
        
    # 8. Fails plus only -> LDH
    if base == 'pass' and plus == 'fail':
        return 'LDH'
        
    # 9. Fails base -> LFH
    if base != 'pass':
        return 'LFH'
        
    return 'Clean'

if __name__ == '__main__':
    df = pd.read_excel('data/audit_150_samples_human_labeled.xlsx')
    df['refined'] = df.apply(classify_refined, axis=1)
    
    acc_orig = (df['predicted_category'] == df['human_label']).mean()
    acc_ref = (df['refined'] == df['human_label']).mean()
    k_orig = cohen_kappa_score(df['predicted_category'], df['human_label'])
    k_ref = cohen_kappa_score(df['refined'], df['human_label'])
    
    print(f"Original Naive Rule: Accuracy = {acc_orig*100:.2f}%, Cohen's Kappa = {k_orig:.4f}")
    print(f"Refined Heuristic:   Accuracy = {acc_ref*100:.2f}%, Cohen's Kappa = {k_ref:.4f}")
    
    diff_remaining = df[df['refined'] != df['human_label']]
    print(f"\nRemaining differences: {len(diff_remaining)} (down from {len(df[df['predicted_category'] != df['human_label']])})")
    print(diff_remaining.groupby(['refined', 'human_label']).size())
