# Filter Cases vs Select Cases

> **Level:** Intro · **Time:** 10 min ·
> **Datasets:** `clinical_example` ·
> **Manual links:** [Preparing and cleaning data — Filter and select cases](../../manual/10-preparing-and-cleaning-data.md) · [Data entry — Transform tools](../../manual/02-data-entry.md)

## Goal

Use **Filter Cases** for a permanent subset and **Select Cases** for a reversible analysis condition, and explain when to use each.

## Steps

1. On **Data**, choose **Clinical Example (synthetic)** (`clinical_example`, 240 rows).
2. First make a **Select Cases** setting. Open **Analyze**, expand **Data Preparation**, open **Select Cases**, enter the condition `"group" = 'A'` and press **Apply to dataset**. `group` is a reserved word in SQL, so the double quotes are the standard way to write it; the app also accepts `group = 'A'`. The result says `Select cases: 73 of 240 cases`. Go to **Data** and note that the row count still shows 240.
3. Open **Analyze → Explore & Describe → Summary Statistics** (under **Descriptives**), choose `score` and run it. The first note reads `Select Cases: "group" = 'A' (73 of 240 cases)` and the table reports N = 73.
4. Turn Select Cases off: open **Select Cases** again, leave the condition empty and apply. Run **Summary Statistics** again: N is back to 240.
5. Now use **Filter Cases** (under **Clean & Filter**) with `"group" = 'B'`. This removes the other rows from the working dataset: the result says the dataset now has 57 rows. Open **Preparation history** (at the top of the **Data Preparation** section) and press **Undo last prep** to get the 240 rows back.

## What you should see

- **Select Cases**: the dataset still holds **240 rows**; analyses use only group A (**n = 73**, `score` mean **30.06**, SD **6.85**, 95% CI of the mean 28.46 to 31.66). Turning it off restores **n = 240** (mean 46.54, SD 15.40).
- **Filter Cases**: after keeping group B the working dataset has **57 rows** and 21 variables; **Undo last prep** restores all 240.
- Every analysis result starts with a note naming the active case settings, and records them in its provenance.

## Common pitfalls

- Expecting Select Cases to edit the file: it does not; Data View still shows all rows, which is useful for checking the condition.
- Using Filter Cases destructively without a backup: it changes the working dataset. **Undo last prep** reverts only the last step. **Reset to original** on the Data page cannot rebuild `clinical_example`, because this dataset is generated inside the app and has no file to reload.
- Forgetting a Select Cases setting is still on when running later analyses: look at the first note of each result, which names the condition.

## Next steps

- [Split File and Weight Cases](split-file-weight-cases.md)
- [Check data: reading the readiness scan](../descriptives/check-data-readiness.md)
