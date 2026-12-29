"""Offline stand-in for load_dataset("csv"). Like the real one, it reads with pandas."""
import pandas


class DatasetGenerationError(Exception):
    pass


class Dataset:
    def __init__(self, data):
        self.data, self.column_names = data, list(data)

    def __len__(self):
        return len(next(iter(self.data.values())))

    def __getitem__(self, name):
        return self.data[name]


def load_dataset(kind, data_files, split, cache_dir, **options):
    try:
        frame = pandas.read_csv(data_files, **options)
    except ValueError as error:
        raise DatasetGenerationError("An error occurred while generating the dataset") from error
    data = {name: [None if cell != cell else cell for cell in frame[name]] for name in frame.columns}
    index = list(frame.index)
    # Row labels that count up by one leave no column behind.
    if type(index[0]) is not int or index != list(range(index[0], index[0] + len(index))):
        levels = zip(*index) if type(index[0]) is tuple else [index]
        data.update({f"__index_level_{i}__": list(level) for i, level in enumerate(levels)})
    return Dataset(data)
