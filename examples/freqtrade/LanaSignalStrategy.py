from freqtrade.strategy import IStrategy
from pandas import DataFrame


class LanaSignalStrategy(IStrategy):
    """Minimal Freqtrade strategy shell for screened static pairlists.

    Feed pairs from the Lana screener into Freqtrade's StaticPairList, then add
    your tested indicator rules here before any dry-run or live deployment.
    """

    timeframe = "5m"
    can_short = False
    minimal_roi = {"0": 0.08}
    stoploss = -0.04
    trailing_stop = True
    trailing_stop_positive = 0.03
    trailing_stop_positive_offset = 0.04
    trailing_only_offset_is_reached = True

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[:, "enter_long"] = 0
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[:, "exit_long"] = 0
        return dataframe
